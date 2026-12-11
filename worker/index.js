/**
 * RAMEIN edge entrypoint.
 * Same-origin API routes prefer the Cloudflare service binding and fall back
 * to the public backend Worker endpoint if the binding is unavailable.
 */
const BACKEND_PATHS = ["/api", "/health", "/ready", "/media"];
const BACKEND_ORIGIN = "https://ramein-api.denyariyazi80.workers.dev";

function isBackendPath(pathname) {
  return BACKEND_PATHS.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
  );
}

function unavailable() {
  return Response.json(
    { detail: "Layanan RAMEIN sedang tidak tersedia. Silakan coba kembali." },
    { status: 503, headers: { "Cache-Control": "no-store" } }
  );
}

function makeUpstreamRequest(target, request, incoming) {
  const upstream = new Request(target, request);
  upstream.headers.set("X-Forwarded-Host", incoming.host);
  upstream.headers.set("X-Forwarded-Proto", "https");
  upstream.headers.delete("host");
  return upstream;
}

function noStore(response) {
  const headers = new Headers(response.headers);
  headers.set("Cache-Control", "no-store");
  headers.delete("access-control-allow-origin");
  headers.delete("access-control-allow-credentials");
  return new Response(response.body, {
    status: response.status,
    statusText: response.statusText,
    headers
  });
}

export default {
  async fetch(request, env) {
    const incoming = new URL(request.url);

    if (isBackendPath(incoming.pathname)) {
      const pathAndQuery = incoming.pathname + incoming.search;
      const serviceTarget = new URL(pathAndQuery, "https://ramein-api.internal");
      const publicTarget = new URL(pathAndQuery, BACKEND_ORIGIN);
      // Route same-origin API calls directly to the public FastAPI Worker.
      // This avoids stale/misconfigured service-binding routes returning an
      // HTML 404 before the request reaches the actual API.
      try {
        const upstreamRequest = makeUpstreamRequest(publicTarget, request.clone(), incoming);
        const response = await fetch(upstreamRequest);
        if (!(response.status === 404 &&
          (response.headers.get("content-type") || "").toLowerCase().includes("text/html"))) {
          return noStore(response);
        }
        console.error("RAMEIN public backend returned an HTML 404; trying service binding fallback");
      } catch (error) {
        console.error("RAMEIN public backend request failed; trying service binding fallback", error);
      }

      if (env.BACKEND && typeof env.BACKEND.fetch === "function") {
        try {
          const fallbackRequest = makeUpstreamRequest(serviceTarget, request.clone(), incoming);
          const fallbackResponse = await env.BACKEND.fetch(fallbackRequest);
          return noStore(fallbackResponse);
        } catch (error) {
          console.error("RAMEIN service binding fallback failed", error);
        }
      }
      return unavailable();
    }

    return env.ASSETS.fetch(request);
  }
};
