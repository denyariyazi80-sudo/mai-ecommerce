import test from "node:test";
import assert from "node:assert/strict";
import worker from "./index.js";

const assets = { fetch: async () => new Response("asset") };

test("configured backend origin is primary and preserves query/auth", async () => {
  const originalFetch = globalThis.fetch;
  let forwarded;
  globalThis.fetch = async (request) => { forwarded = request; return Response.json({ id: 1 }); };
  try {
    const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/me?view=full", {
      headers: { Authorization: "Bearer test-token" }
    }), { BACKEND_ORIGIN: "https://api.example.test", ASSETS: assets });
    assert.equal(response.status, 200);
    assert.equal(forwarded.url, "https://api.example.test/api/v1/auth/me?view=full");
    assert.equal(forwarded.headers.get("authorization"), "Bearer test-token");
    assert.equal(forwarded.headers.get("x-forwarded-host"), "ramein.example.test");
  } finally { globalThis.fetch = originalFetch; }
});

test("POST login preserves method and JSON body through configured backend", async () => {
  const originalFetch = globalThis.fetch;
  let forwarded;
  globalThis.fetch = async (request) => { forwarded = request; return Response.json({ detail: "Username atau password salah" }, { status: 401 }); };
  try {
    const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/login", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: "buyer", password: "example-password" })
    }), { BACKEND_ORIGIN: "https://api.example.test", ASSETS: assets });
    assert.equal(response.status, 401);
    assert.equal(forwarded.method, "POST");
    assert.deepEqual(await forwarded.json(), { username: "buyer", password: "example-password" });
  } finally { globalThis.fetch = originalFetch; }
});

test("health, readiness and media paths are forwarded to configured backend", async () => {
  const originalFetch = globalThis.fetch;
  const seen = [];
  globalThis.fetch = async (request) => { seen.push(new URL(request.url).pathname + new URL(request.url).search); return Response.json({ status: "ok" }); };
  try {
    for (const path of ["/health", "/ready", "/media/products/item.webp?download=1"]) {
      const response = await worker.fetch(new Request("https://ramein.example.test" + path), {
        BACKEND_ORIGIN: "https://api.example.test", ASSETS: assets
      });
      assert.equal(response.status, 200);
    }
    assert.deepEqual(seen, ["/health", "/ready", "/media/products/item.webp?download=1"]);
  } finally { globalThis.fetch = originalFetch; }
});

test("retries transient backend 503 through the internal service binding", async () => {
  const originalFetch = globalThis.fetch;
  let bindingCalled = false;
  globalThis.fetch = async () => Response.json({ detail: "temporarily unavailable" }, { status: 503 });
  try {
    const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/login", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: "{}"
    }), {
      BACKEND_ORIGIN: "https://api.example.test",
      API: { fetch: async () => { bindingCalled = true; return Response.json({ detail: "Invalid input" }, { status: 422 }); } },
      ASSETS: assets
    });
    assert.equal(response.status, 422);
    assert.equal(bindingCalled, true);
  } finally { globalThis.fetch = originalFetch; }
});

test("returns backend 503 when both public origin and internal binding are unavailable", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => Response.json({ detail: "Database is not ready" }, { status: 503 });
  try {
    const response = await worker.fetch(new Request("https://ramein.example.test/ready"), {
      BACKEND_ORIGIN: "https://api.example.test",
      API: { fetch: async () => Response.json({ detail: "Database is not ready" }, { status: 503 }) },
      ASSETS: assets
    });
    assert.equal(response.status, 503);
    assert.deepEqual(await response.json(), { detail: "Layanan RAMEIN sedang tidak tersedia. Silakan coba kembali." });
  } finally { globalThis.fetch = originalFetch; }
});

test("uses service binding only when configured backend cannot route", async () => {
  const originalFetch = globalThis.fetch;
  let bindingRequest;
  globalThis.fetch = async () => new Response("not found", { status: 404 });
  try {
    const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/login", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: "{}"
    }), {
      BACKEND_ORIGIN: "https://api.example.test",
      API: { fetch: async (request) => { bindingRequest = request; return Response.json({ detail: "Invalid input" }, { status: 422 }); } },
      ASSETS: assets
    });
    assert.equal(response.status, 422);
    assert.equal(bindingRequest.url, "https://ramein-api.internal/api/v1/auth/login");
  } finally { globalThis.fetch = originalFetch; }
});

test("returns 503 when no valid backend route is available", async () => {
  const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/me"), {
    BACKEND_ORIGIN: "not-a-valid-origin",
    ASSETS: assets
  });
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
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => Response.json({ private: true });
  try {
    const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/me"), {
      BACKEND_ORIGIN: "https://api.example.test", ASSETS: assets
    });
    assert.equal(response.headers.get("cache-control"), "no-store");
  } finally { globalThis.fetch = originalFetch; }
});
