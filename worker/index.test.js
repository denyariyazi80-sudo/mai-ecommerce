import test from "node:test";
import assert from "node:assert/strict";
import worker from "./index.js";

function mockEnv(fetchBackend) {
  return {
    BACKEND: { fetch: fetchBackend },
    ASSETS: { fetch: async () => new Response("unexpected asset") }
  };
}

test("API requests are proxied through the Cloudflare service binding", async () => {
  const originalFetch = globalThis.fetch;
  let forwarded;
  globalThis.fetch = async (request) => {
    forwarded = request;
    return Response.json({ status: "ok" });
  };
  try {
    const response = await worker.fetch(
      new Request("https://ramein.denyariyazi80.workers.dev/api/v1/auth/me?view=full", {
        headers: { Authorization: "Bearer test-token" }
      }),
      mockEnv(async (request) => { forwarded = request; return Response.json({ status: "ok" }); })
    );
    assert.equal(response.status, 200);
    assert.equal(forwarded.url, "https://ramein.denyariyazi80.workers.dev/api/v1/auth/me?view=full");
    assert.equal(forwarded.headers.get("authorization"), "Bearer test-token");
    assert.equal(forwarded.headers.get("x-forwarded-host"), "ramein.denyariyazi80.workers.dev");
    assert.equal(response.headers.get("cache-control"), "no-store");
  } finally { globalThis.fetch = originalFetch; }
});

test("health and readiness requests use the service binding", async () => {
  const originalFetch = globalThis.fetch;
  const forwarded = [];
  globalThis.fetch = async () => { throw new Error("public fallback should not be used"); };
  try {
    const env = mockEnv(async (request) => {
      forwarded.push(new URL(request.url).pathname);
      return Response.json({ status: "ok" });
    });
    for (const path of ["/health", "/ready"]) {
      const response = await worker.fetch(new Request(`https://ramein.example.test${path}`), env);
      assert.equal(response.status, 200);
    }
    assert.deepEqual(forwarded, ["/health", "/ready"]);
  } finally { globalThis.fetch = originalFetch; }
});

test("POST login preserves method, JSON body, and content type through service binding", async () => {
  const originalFetch = globalThis.fetch;
  let forwarded;
  const payload = JSON.stringify({ username: "buyer@example.com", password: "strong-password-123" });
  globalThis.fetch = async () => { throw new Error("public fallback should not be used"); };
  try {
    const response = await worker.fetch(
      new Request("https://ramein.example.test/api/v1/auth/login", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: payload
      }),
      mockEnv(async (request) => { forwarded = request; return Response.json({ access_token: "test-token" }); })
    );
    assert.equal(response.status, 200);
    assert.equal(forwarded.url, "https://ramein.example.test/api/v1/auth/login");
    assert.equal(forwarded.method, "POST");
    assert.equal(forwarded.headers.get("content-type"), "application/json");
    assert.equal(await forwarded.text(), payload);
  } finally { globalThis.fetch = originalFetch; }
});

test("API requests fall back to the public backend when the service binding is missing", async () => {
  const originalFetch = globalThis.fetch;
  let forwarded;
  globalThis.fetch = async (request) => {
    forwarded = request;
    return Response.json({ detail: "Backend authentication service unavailable" }, { status: 503 });
  };

  try {
    const request = new Request("https://ramein.example.test/api/v1/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: "test-buyer", password: "test-password-123" })
    });
    const response = await worker.fetch(request, {
      ASSETS: { fetch: async () => new Response("unexpected asset") }
    });

    assert.equal(response.status, 503);
    assert.equal(forwarded.url, "https://ramein-api.denyariyazi80.workers.dev/api/v1/auth/login");
    assert.equal(forwarded.method, "POST");
    assert.equal(forwarded.headers.get("content-type"), "application/json");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("non-API routes are served by static assets", async () => {
  const request = new Request("https://ramein.example.test/");
  const response = await worker.fetch(request, {
    BACKEND: { fetch: async () => new Response("unexpected backend") },
    ASSETS: { fetch: async (assetRequest) => new Response(new URL(assetRequest.url).pathname) }
  });
  assert.equal(await response.text(), "/");
});

test("media paths and query strings are preserved through service binding", async () => {
  const originalFetch = globalThis.fetch;
  let forwardedUrl;
  globalThis.fetch = async () => { throw new Error("public fallback should not be used"); };
  try {
    const response = await worker.fetch(
      new Request("https://ramein.example.test/media/products/item.webp?download=1"),
      mockEnv(async (request) => { forwardedUrl = request.url; return new Response("image"); })
    );
    assert.equal(response.status, 200);
    assert.equal(forwardedUrl, "https://ramein.example.test/media/products/item.webp?download=1");
  } finally { globalThis.fetch = originalFetch; }
});

test("backend redirects from service binding are returned without being followed", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => { throw new Error("public fallback should not be used"); };
  try {
    const response = await worker.fetch(
      new Request("https://ramein.example.test/api/v1/auth/login", { method: "POST" }),
      mockEnv(async () => new Response(null, {
        status: 307, headers: { Location: "https://login.example.test/" }
      }))
    );
    assert.equal(response.status, 307);
    assert.equal(response.headers.get("location"), "https://login.example.test/");
  } finally { globalThis.fetch = originalFetch; }
});

test("POST register is forwarded through the service binding", async () => {
  const originalFetch = globalThis.fetch;
  let forwarded;
  globalThis.fetch = async () => { throw new Error("public fallback should not be used"); };
  try {
    const payload = JSON.stringify({ username: "buyer-test", password: "not-a-real-password" });
    const response = await worker.fetch(
      new Request("https://ramein.example.test/api/v1/auth/register", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: payload
      }),
      mockEnv(async (request) => {
        forwarded = request;
        return Response.json({ detail: "validation reached" }, { status: 422 });
      })
    );
    assert.equal(response.status, 422);
    assert.equal(forwarded.url, "https://ramein.example.test/api/v1/auth/register");
    assert.equal(forwarded.method, "POST");
    assert.equal(await forwarded.text(), payload);
  } finally { globalThis.fetch = originalFetch; }
});
