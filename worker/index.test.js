import test from "node:test";
import assert from "node:assert/strict";
import worker from "./index.js";

const assets = { fetch: async () => new Response("asset") };

test("GET API request uses service binding and preserves query and auth header", async () => {
  let forwarded;
  const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/me?view=full", {
    headers: { Authorization: "Bearer test-token" }
  }), {
    API: { fetch: async (request) => { forwarded = request; return Response.json({ id: 1 }); } },
    ASSETS: assets
  });
  assert.equal(response.status, 200);
  assert.equal(forwarded.url, "https://ramein-api.internal/api/v1/auth/me?view=full");
  assert.equal(forwarded.headers.get("authorization"), "Bearer test-token");
  assert.equal(forwarded.headers.get("x-forwarded-host"), "ramein.example.test");
});

test("POST login preserves method, JSON body and content type through service binding", async () => {
  let forwarded;
  const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/login", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username: "buyer", password: "example-password" })
  }), {
    API: { fetch: async (request) => { forwarded = request; return Response.json({ detail: "Username atau password salah" }, { status: 401 }); } },
    ASSETS: assets
  });
  assert.equal(response.status, 401);
  assert.equal(forwarded.method, "POST");
  assert.equal(forwarded.headers.get("content-type"), "application/json");
  assert.deepEqual(await forwarded.json(), { username: "buyer", password: "example-password" });
});

test("health, readiness and media paths are forwarded", async () => {
  const seen = [];
  for (const path of ["/health", "/ready", "/media/products/item.webp?download=1"]) {
    const response = await worker.fetch(new Request("https://ramein.example.test" + path), {
      API: { fetch: async (request) => { seen.push(new URL(request.url).pathname + new URL(request.url).search); return Response.json({ status: "ok" }); } },
      ASSETS: assets
    });
    assert.equal(response.status, 200);
  }
  assert.deepEqual(seen, ["/health", "/ready", "/media/products/item.webp?download=1"]);
});

test("preserves FastAPI 503 responses instead of masking database readiness errors", async () => {
  const originalFetch = globalThis.fetch;
  let fallbackCalled = false;
  globalThis.fetch = async () => { fallbackCalled = true; return new Response("placeholder", { status: 404 }); };
  try {
    const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/login", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ username: "buyer", password: "example-password" })
    }), {
      API: { fetch: async () => Response.json({ detail: "Database is not ready" }, { status: 503 }) },
      ASSETS: assets
    });
    assert.equal(response.status, 503);
    assert.deepEqual(await response.json(), { detail: "Database is not ready" });
    assert.equal(fallbackCalled, false);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("falls back to public API when service binding returns a routing error", async () => {
  const originalFetch = globalThis.fetch;
  let fallbackRequest;
  globalThis.fetch = async (request) => {
    fallbackRequest = request;
    return Response.json({ detail: "Username atau password salah" }, { status: 401 });
  };
  try {
    const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/login?source=browser", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: "buyer", password: "example-password" })
    }), {
      API: { fetch: async () => Response.json({ detail: "Not Found" }, { status: 404 }) },
      ASSETS: assets
    });
    assert.equal(response.status, 401);
    assert.equal(fallbackRequest.url, "https://ramein-api.denyariyazi80.workers.dev/api/v1/auth/login?source=browser");
    assert.equal(fallbackRequest.method, "POST");
    assert.deepEqual(await fallbackRequest.json(), { username: "buyer", password: "example-password" });
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("returns 503 when both service binding and public API fallback fail", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => new Response("Cloudflare placeholder", { status: 404 });
  try {
    const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/me"), {
      API: { fetch: async () => { throw new Error("binding unavailable"); } },
      ASSETS: assets
    });
    assert.equal(response.status, 503);
    assert.equal(response.headers.get("cache-control"), "no-store");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("non-API HTML is served without browser or CDN caching", async () => {
  const response = await worker.fetch(new Request("https://ramein.example.test/"), {
    ASSETS: { fetch: async () => new Response("<html>RAMEIN</html>", { headers: { "Content-Type": "text/html" } }) }
  });
  assert.equal(await response.text(), "<html>RAMEIN</html>");
  assert.match(response.headers.get("cache-control"), /no-store/);
});

test("backend responses are never cached", async () => {
  const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/me"), {
    API: { fetch: async () => Response.json({ private: true }) },
    ASSETS: assets
  });
  assert.equal(response.headers.get("cache-control"), "no-store");
});
