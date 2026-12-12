import test from "node:test";
import assert from "node:assert/strict";
import worker from "./index.js";

const assets = { fetch: async () => new Response("asset") };

test("GET API request goes to canonical API Worker and preserves query and auth header", async () => {
  const originalFetch = globalThis.fetch;
  let forwarded;
  globalThis.fetch = async (request) => {
    forwarded = request;
    return Response.json({ id: 1 }, { status: 200 });
  };
  try {
    const response = await worker.fetch(
      new Request("https://ramein.example.test/api/v1/auth/me?view=full", {
        headers: { Authorization: "Bearer test-token" }
      }),
      { ASSETS: assets }
    );
    assert.equal(response.status, 200);
    assert.equal(forwarded.url, "https://ramein-api.denyariyazi80.workers.dev/api/v1/auth/me?view=full");
    assert.equal(forwarded.headers.get("authorization"), "Bearer test-token");
    assert.equal(forwarded.headers.get("x-forwarded-host"), "ramein.example.test");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("POST login preserves method, JSON body and content type", async () => {
  const originalFetch = globalThis.fetch;
  let forwarded;
  globalThis.fetch = async (request) => {
    forwarded = request;
    return Response.json({ detail: "Username atau password salah" }, { status: 401 });
  };
  try {
    const payload = JSON.stringify({ username: "buyer", password: "example-password" });
    const response = await worker.fetch(
      new Request("https://ramein.example.test/api/v1/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: payload
      }),
      { ASSETS: assets }
    );
    assert.equal(response.status, 401);
    assert.equal(forwarded.method, "POST");
    assert.equal(forwarded.headers.get("content-type"), "application/json");
    assert.deepEqual(await forwarded.json(), { username: "buyer", password: "example-password" });
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("health, readiness and media paths are forwarded", async () => {
  const originalFetch = globalThis.fetch;
  const seen = [];
  globalThis.fetch = async (request) => {
    seen.push(new URL(request.url).pathname + new URL(request.url).search);
    return Response.json({ status: "ok" });
  };
  try {
    for (const path of ["/health", "/ready", "/media/products/item.webp?download=1"]) {
      const response = await worker.fetch(new Request("https://ramein.example.test" + path), { ASSETS: assets });
      assert.equal(response.status, 200);
    }
    assert.deepEqual(seen, ["/health", "/ready", "/media/products/item.webp?download=1"]);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("non-API paths are served by static assets and HTML is not cached", async () => {
  const response = await worker.fetch(new Request("https://ramein.example.test/"), {
    ASSETS: { fetch: async () => new Response("<html>RAMEIN</html>", { headers: { "Content-Type": "text/html" } }) }
  });
  assert.equal(await response.text(), "<html>RAMEIN</html>");
  assert.match(response.headers.get("cache-control"), /no-store/);
});

test("backend response is never cached", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => Response.json({ private: true });
  try {
    const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/me"), { ASSETS: assets });
    assert.equal(response.headers.get("cache-control"), "no-store");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("returns a clear 503 if canonical API Worker cannot be reached", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => { throw new Error("upstream unavailable"); };
  try {
    const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/me"), { ASSETS: assets });
    assert.equal(response.status, 503);
    assert.equal(response.headers.get("cache-control"), "no-store");
  } finally {
    globalThis.fetch = originalFetch;
  }
});
