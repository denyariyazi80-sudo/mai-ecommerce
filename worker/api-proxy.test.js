import test from "node:test";
import assert from "node:assert/strict";
import apiProxy from "./api-proxy.js";

test("API proxy preserves POST JSON body, path and forwarded headers", async () => {
  const originalFetch = globalThis.fetch;
  let forwarded;
  globalThis.fetch = async (request) => {
    forwarded = request;
    return Response.json({ accepted: true }, { headers: { "Access-Control-Allow-Origin": "*" } });
  };
  try {
    const response = await apiProxy.fetch(new Request("https://ramein-api.workers.dev/api/v1/external-ad-requests?source=public", {
      method: "POST",
      headers: { "Content-Type": "application/json", Origin: "https://ramein.denyariyazi80.workers.dev" },
      body: JSON.stringify({ company_name: "UMKM Demo", email: "demo@example.com" })
    }), { BACKEND_ORIGIN: "https://api.example.test" });
    assert.equal(response.status, 200);
    assert.equal(forwarded.url, "https://api.example.test/api/v1/external-ad-requests?source=public");
    assert.equal(forwarded.method, "POST");
    assert.deepEqual(await forwarded.json(), { company_name: "UMKM Demo", email: "demo@example.com" });
    assert.equal(forwarded.headers.get("x-forwarded-host"), "ramein-api.workers.dev");
    assert.equal(response.headers.get("access-control-allow-origin"), "https://ramein.denyariyazi80.workers.dev");
    assert.equal(response.headers.get("cache-control"), "no-store");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("API proxy preserves GET query strings", async () => {
  const originalFetch = globalThis.fetch;
  let forwarded;
  globalThis.fetch = async (request) => { forwarded = request; return Response.json([]); };
  try {
    const response = await apiProxy.fetch(new Request("https://ramein-api.workers.dev/api/v1/external-ad-slots?active=true"), {
      BACKEND_ORIGIN: "https://api.example.test"
    });
    assert.equal(response.status, 200);
    assert.equal(forwarded.url, "https://api.example.test/api/v1/external-ad-slots?active=true");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("API proxy fails closed when backend origin is missing or invalid", async () => {
  for (const value of [undefined, "http://api.example.test", "not-a-url"]) {
    const response = await apiProxy.fetch(new Request("https://ramein-api.workers.dev/ready"), { BACKEND_ORIGIN: value });
    assert.equal(response.status, 503);
    assert.equal(response.headers.get("cache-control"), "no-store");
  }
});
