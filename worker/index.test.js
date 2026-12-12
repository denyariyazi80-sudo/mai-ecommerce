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

test("returns 503 when service binding throws and never calls public cross-worker fallback", async () => {
  const response = await worker.fetch(
    new Request("https://ramein.example.test/api/v1/auth/login", { method: "POST", body: "{}" }),
    { API: { fetch: async () => { throw new Error("binding unavailable"); } }, ASSETS: assets }
  );
  assert.equal(response.status, 503);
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
