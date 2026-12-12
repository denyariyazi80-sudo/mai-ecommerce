import test from "node:test";
import assert from "node:assert/strict";
import worker from "./index.js";

const assets = { fetch: async () => new Response("asset") };

test("GET API request uses the named service binding and preserves query and auth header", async () => {
  let forwarded;
  const response = await worker.fetch(
    new Request("https://ramein.example.test/api/v1/auth/me?view=full", {
      headers: { Authorization: "Bearer test-token" }
    }),
    {
      API: { fetch: async (request) => {
        forwarded = request;
        return Response.json({ id: 1 }, { status: 200 });
      } },
      ASSETS: assets
    }
  );
  assert.equal(response.status, 200);
  assert.equal(forwarded.url, "https://ramein-api.internal/api/v1/auth/me?view=full");
  assert.equal(forwarded.headers.get("authorization"), "Bearer test-token");
  assert.equal(forwarded.headers.get("x-forwarded-host"), "ramein.example.test");
});

test("POST login preserves method, JSON body and content type through service binding", async () => {
  let forwarded;
  const payload = JSON.stringify({ username: "buyer", password: "example-password" });
  const response = await worker.fetch(
    new Request("https://ramein.example.test/api/v1/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: payload
    }),
    {
      API: { fetch: async (request) => {
        forwarded = request;
        return Response.json({ detail: "Username atau password salah" }, { status: 401 });
      } },
      ASSETS: assets
    }
  );
  assert.equal(response.status, 401);
  assert.equal(forwarded.method, "POST");
  assert.equal(forwarded.headers.get("content-type"), "application/json");
  assert.deepEqual(await forwarded.json(), { username: "buyer", password: "example-password" });
});

test("health, readiness and media paths are forwarded unchanged", async () => {
  const seen = [];
  for (const path of ["/health", "/ready", "/media/products/item.webp?download=1"]) {
    const response = await worker.fetch(new Request("https://ramein.example.test" + path), {
      API: { fetch: async (request) => {
        seen.push(new URL(request.url).pathname + new URL(request.url).search);
        return Response.json({ status: "ok" });
      } },
      ASSETS: assets
    });
    assert.equal(response.status, 200);
  }
  assert.deepEqual(seen, ["/health", "/ready", "/media/products/item.webp?download=1"]);
});

test("returns 503 when API service binding is not configured", async () => {
  const response = await worker.fetch(
    new Request("https://ramein.example.test/api/v1/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: "buyer", password: "example-password" })
    }),
    { ASSETS: assets }
  );
  assert.equal(response.status, 503);
});

test("falls back to public API when service binding responds with 404", async () => {
  const originalFetch = globalThis.fetch;
  let fallbackCalled = false;
  globalThis.fetch = async (request) => {
    fallbackCalled = true;
    assert.equal(request.url, "https://ramein-api.denyariyazi80.workers.dev/api/v1/auth/login");
    return Response.json({ detail: "Username atau password salah" }, { status: 401 });
  };
  try {
    const response = await worker.fetch(
      new Request("https://ramein.example.test/api/v1/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: "buyer", password: "example-password" })
      }),
      {
        API: { fetch: async () => Response.json({ detail: "Not Found" }, { status: 404 }) },
        BACKEND_ORIGIN: "https://ramein-api.denyariyazi80.workers.dev",
        ASSETS: assets
      }
    );
    assert.equal(response.status, 401);
    assert.equal(fallbackCalled, true);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("falls back to the public API Worker when service binding throws and preserves login body", async () => {
  const originalFetch = globalThis.fetch;
  let fallbackRequest;
  globalThis.fetch = async (request) => {
    fallbackRequest = request;
    return Response.json({ detail: "Username atau password salah" }, { status: 401 });
  };
  try {
    const payload = JSON.stringify({ username: "buyer", password: "example-password" });
    const response = await worker.fetch(
      new Request("https://ramein.example.test/api/v1/auth/login?source=browser", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: payload
      }),
      {
        API: { fetch: async () => { throw new Error("binding unavailable"); } },
        BACKEND_ORIGIN: "https://ramein-api.denyariyazi80.workers.dev",
        ASSETS: assets
      }
    );
    assert.equal(response.status, 401);
    assert.equal(fallbackRequest.url, "https://ramein-api.denyariyazi80.workers.dev/api/v1/auth/login?source=browser");
    assert.equal(fallbackRequest.method, "POST");
    assert.equal(fallbackRequest.headers.get("content-type"), "application/json");
    assert.deepEqual(await fallbackRequest.json(), { username: "buyer", password: "example-password" });
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("non-API paths are served by static assets", async () => {
  const response = await worker.fetch(new Request("https://ramein.example.test/"), {
    ASSETS: { fetch: async (request) => new Response(new URL(request.url).pathname) }
  });
  assert.equal(await response.text(), "/");
});

test("backend response is never cached", async () => {
  const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/me"), {
    API: { fetch: async () => Response.json({ private: true }) },
    ASSETS: assets
  });
  assert.equal(response.headers.get("cache-control"), "no-store");
});
