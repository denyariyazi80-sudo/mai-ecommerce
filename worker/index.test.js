import test from "node:test";
import assert from "node:assert/strict";
import worker from "./index.js";

test("API requests are proxied to the configured backend origin", async () => {
  const originalFetch = globalThis.fetch;
  let forwarded;
  globalThis.fetch = async (request) => {
    forwarded = request;
    return Response.json({ status: "ok" }, { status: 200 });
  };

  try {
    const request = new Request("https://ramein.denyariyazi80.workers.dev/api/v1/auth/me?view=full", {
      method: "GET",
      headers: { Authorization: "Bearer test-token" }
    });
    const response = await worker.fetch(request, {
      BACKEND_ORIGIN: "https://api.example.test",
      ASSETS: { fetch: async () => new Response("unexpected asset") }
    });

    assert.equal(response.status, 200);
    assert.equal(forwarded.url, "https://api.example.test/api/v1/auth/me?view=full");
    assert.equal(forwarded.method, "GET");
    assert.equal(forwarded.headers.get("authorization"), "Bearer test-token");
    assert.equal(forwarded.headers.get("x-forwarded-host"), "ramein.denyariyazi80.workers.dev");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("falls back to the public API origin when the service binding throws", async () => {
  const originalFetch = globalThis.fetch;
  let fallbackUrl;
  globalThis.fetch = async (request) => {
    fallbackUrl = request.url;
    return Response.json({ status: "ok", service: "mai-ecommerce-api" }, { status: 200 });
  };

  try {
    const response = await worker.fetch(
      new Request("https://ramein.example.test/api/v1/auth/login", { method: "POST", body: "{}" }),
      {
        API: { fetch: async () => { throw new Error("service binding unavailable"); } },
        BACKEND_ORIGIN: "https://api.example.test",
        ASSETS: { fetch: async () => new Response("unexpected asset") }
      }
    );
    assert.equal(response.status, 200);
    assert.equal(fallbackUrl, "https://api.example.test/api/v1/auth/login");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("falls back to the public API origin when the service binding returns 503", async () => {
  const originalFetch = globalThis.fetch;
  let fallbackRequest;
  globalThis.fetch = async (request) => {
    fallbackRequest = request;
    return Response.json({ detail: "upstream ok" }, { status: 200 });
  };

  try {
    const payload = JSON.stringify({ username: "buyer", password: "example-password" });
    const response = await worker.fetch(
      new Request("https://ramein.example.test/api/v1/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: payload
      }),
      {
        API: { fetch: async (request) => {
          await request.text(); // simulate the binding consuming the POST stream
          return Response.json({ detail: "binding unavailable" }, { status: 503 });
        } },
        BACKEND_ORIGIN: "https://api.example.test",
        ASSETS: { fetch: async () => new Response("unexpected asset") }
      }
    );
    assert.equal(response.status, 200);
    assert.equal(fallbackRequest.url, "https://api.example.test/api/v1/auth/login");
    assert.equal(await fallbackRequest.text(), payload);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("falls back to the public API origin when the service binding returns a Cloudflare 404", async () => {
  const originalFetch = globalThis.fetch;
  let fallbackUrl;
  globalThis.fetch = async (request) => {
    fallbackUrl = request.url;
    return Response.json({ status: "ready", database: "connected" }, { status: 200 });
  };

  try {
    const response = await worker.fetch(
      new Request("https://ramein.example.test/ready"),
      {
        API: { fetch: async () => new Response("There is nothing here yet", { status: 404 }) },
        BACKEND_ORIGIN: "https://api.example.test",
        ASSETS: { fetch: async () => new Response("unexpected asset") }
      }
    );
    assert.equal(response.status, 200);
    assert.equal(fallbackUrl, "https://api.example.test/ready");
    assert.deepEqual(await response.json(), { status: "ready", database: "connected" });
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("health checks are proxied to FastAPI", async () => {
  const originalFetch = globalThis.fetch;
  let forwardedUrl;
  globalThis.fetch = async (request) => {
    forwardedUrl = request.url;
    return Response.json({ status: "ok", service: "mai-ecommerce-api" }, { status: 200 });
  };

  try {
    const response = await worker.fetch(new Request("https://ramein.example.test/health"), {
      BACKEND_ORIGIN: "https://api.example.test",
      ASSETS: { fetch: async () => new Response("unexpected asset") }
    });
    assert.equal(response.status, 200);
    assert.equal(forwardedUrl, "https://api.example.test/health");
    assert.deepEqual(await response.json(), { status: "ok", service: "mai-ecommerce-api" });
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("POST login requests preserve method, JSON body, and content type", async () => {
  const originalFetch = globalThis.fetch;
  let forwarded;
  globalThis.fetch = async (request) => {
    forwarded = request;
    return Response.json({ access_token: "test-token" }, { status: 200 });
  };

  try {
    const payload = JSON.stringify({ username: "buyer@example.com", password: "strong-password-123" });
    const request = new Request("https://ramein.example.test/api/v1/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: payload
    });
    const response = await worker.fetch(request, {
      BACKEND_ORIGIN: "https://api.example.test",
      ASSETS: { fetch: async () => new Response("unexpected asset") }
    });

    assert.equal(response.status, 200);
    assert.equal(forwarded.url, "https://api.example.test/api/v1/auth/login");
    assert.equal(forwarded.method, "POST");
    assert.equal(forwarded.headers.get("content-type"), "application/json");
    assert.equal(await forwarded.text(), payload);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("API requests fail closed when BACKEND_ORIGIN is missing or invalid", async () => {
  const request = new Request("https://ramein.denyariyazi80.workers.dev/api/v1/auth/login", { method: "POST" });
  const missing = await worker.fetch(request, { ASSETS: { fetch: async () => new Response("asset") } });
  assert.equal(missing.status, 503);

  const invalid = await worker.fetch(request, {
    BACKEND_ORIGIN: "http://unsafe.example.test",
    ASSETS: { fetch: async () => new Response("asset") }
  });
  assert.equal(invalid.status, 503);
});

test("non-API routes are served by the static asset binding", async () => {
  const request = new Request("https://ramein.denyariyazi80.workers.dev/");
  const response = await worker.fetch(request, {
    BACKEND_ORIGIN: "https://api.example.test",
    ASSETS: { fetch: async (assetRequest) => new Response(new URL(assetRequest.url).pathname) }
  });
  assert.equal(await response.text(), "/");
});


test("readiness and media endpoints are proxied without rewriting their paths", async () => {
  const originalFetch = globalThis.fetch;
  const forwarded = [];
  globalThis.fetch = async (request) => {
    forwarded.push(new URL(request.url).pathname + new URL(request.url).search);
    return Response.json({ status: "ready" }, { status: 200 });
  };

  try {
    for (const path of ["/ready", "/media/products/item.webp?download=1"]) {
      const response = await worker.fetch(new Request(`https://ramein.example.test${path}`), {
        BACKEND_ORIGIN: "https://api.example.test",
        ASSETS: { fetch: async () => new Response("unexpected asset") }
      });
      assert.equal(response.status, 200);
    }
    assert.deepEqual(forwarded, ["/ready", "/media/products/item.webp?download=1"]);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("backend redirects are returned as redirects and are not followed by the edge proxy", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => new Response(null, {
    status: 307,
    headers: { Location: "https://login.example.test/" }
  });

  try {
    const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/login", { method: "POST" }), {
      BACKEND_ORIGIN: "https://api.example.test",
      ASSETS: { fetch: async () => new Response("unexpected asset") }
    });
    assert.equal(response.status, 307);
    assert.equal(response.headers.get("location"), "https://login.example.test/");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("backend responses are never cached by the browser", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => Response.json({ private: true }, { status: 200 });

  try {
    const response = await worker.fetch(new Request("https://ramein.example.test/api/v1/auth/me"), {
      BACKEND_ORIGIN: "https://api.example.test",
      ASSETS: { fetch: async () => new Response("unexpected asset") }
    });
    assert.equal(response.headers.get("cache-control"), "no-store");
  } finally {
    globalThis.fetch = originalFetch;
  }
});
