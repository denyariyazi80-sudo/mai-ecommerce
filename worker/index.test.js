import test from "node:test";
import assert from "node:assert/strict";
import worker from "./index.js";

const assets = { fetch: async () => new Response("asset") };

test("private API service binding is primary and preserves query/auth", async () => {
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

test("POST login preserves method and JSON body through service binding", async () => {
  let forwarded;
  const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username: "buyer", password: "example-password" })
  }), {
    API: { fetch: async (request) => { forwarded = request; return Response.json({ detail: "invalid" }, { status: 401 }); } },
    ASSETS: assets
  });
  assert.equal(response.status, 401);
  assert.equal(forwarded.method, "POST");
  assert.deepEqual(await forwarded.json(), { username: "buyer", password: "example-password" });
});

test("health, readiness and media paths use the service binding", async () => {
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

test("falls back to a configured HTTPS origin only when the service binding throws", async () => {
  const originalFetch = globalThis.fetch;
  let forwarded;
  globalThis.fetch = async (request) => { forwarded = request; return Response.json({ ok: true }); };
  try {
    const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/me"), {
      API: { fetch: async () => { throw new Error("binding unavailable"); } },
      BACKEND_ORIGIN: "https://api.example.test",
      ASSETS: assets
    });
    assert.equal(response.status, 200);
    assert.equal(forwarded.url, "https://api.example.test/api/v1/auth/me");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("returns 503 when no backend route is configured", async () => {
  const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/me"), { ASSETS: assets });
  assert.equal(response.status, 503);
  assert.equal(response.headers.get("cache-control"), "no-store");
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

test("falls back to the existing public API Worker when service binding returns 503", async () => {
  const originalFetch = globalThis.fetch;
  let fallbackUrl;
  globalThis.fetch = async (request) => {
    fallbackUrl = request.url;
    return Response.json({ slots: 4 });
  };
  try {
    const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/external-ad-slots"), {
      API: { fetch: async () => Response.json({ detail: "temporarily unavailable" }, { status: 503 }) },
      ASSETS: assets
    });
    assert.equal(response.status, 200);
    assert.equal(fallbackUrl, "https://ramein-api.denyariyazi80.workers.dev/api/v1/external-ad-slots");
    assert.deepEqual(await response.json(), { slots: 4 });
  } finally {
    globalThis.fetch = originalFetch;
  }
});
