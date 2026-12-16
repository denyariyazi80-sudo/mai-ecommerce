const FRONTEND_ORIGINS = new Set([
  "https://ramein.denyariyazi80.workers.dev",
]);

function corsHeaders(request) {
  const origin = request.headers.get("Origin");
  const headers = new Headers({ "Vary": "Origin" });
  if (origin && FRONTEND_ORIGINS.has(origin)) {
    headers.set("Access-Control-Allow-Origin", origin);
    headers.set("Access-Control-Allow-Credentials", "true");
    headers.set("Access-Control-Allow-Methods", "GET, HEAD, POST, PUT, PATCH, DELETE, OPTIONS");
    headers.set("Access-Control-Allow-Headers", "Authorization, Content-Type, Idempotency-Key");
    headers.set("Access-Control-Max-Age", "86400");
  }
  return headers;
}

function validBackendOrigin(value) {
  if (typeof value !== "string" || !value.trim()) return null;
  try {
    const url = new URL(value.trim());
    if (url.protocol !== "https:" || url.pathname !== "/" || url.search || url.hash) return null;
    return url.origin;
  } catch {
    return null;
  }
}

function unavailable(request) {
  const headers = corsHeaders(request);
  headers.set("Cache-Control", "no-store");
  return Response.json(
    { detail: "Backend RAMEIN belum tersedia. Silakan hubungi administrator." },
    { status: 503, headers }
  );
}

export default {
  async fetch(request, env) {
    const cors = corsHeaders(request);
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: cors });
    }

    const origin = validBackendOrigin(env.BACKEND_ORIGIN);
    if (!origin) {
      console.error("RAMEIN API proxy is missing a valid BACKEND_ORIGIN");
      return unavailable(request);
    }

    const incoming = new URL(request.url);
    const headers = new Headers(request.headers);
    headers.delete("host");
    headers.set("X-Forwarded-Host", incoming.host);
    headers.set("X-Forwarded-Proto", "https");
    const init = { method: request.method, headers, redirect: "manual" };
    if (request.method !== "GET" && request.method !== "HEAD") {
      init.body = await request.arrayBuffer();
    }

    try {
      const target = new URL(incoming.pathname + incoming.search, origin);
      const upstream = await fetch(new Request(target, init));
      const responseHeaders = new Headers(upstream.headers);
      responseHeaders.set("Cache-Control", "no-store");
      for (const [key, value] of cors) responseHeaders.set(key, value);
      return new Response(upstream.body, {
        status: upstream.status,
        statusText: upstream.statusText,
        headers: responseHeaders
      });
    } catch (error) {
      console.error("RAMEIN API upstream request failed", error);
      return unavailable(request);
    }
  }
};
