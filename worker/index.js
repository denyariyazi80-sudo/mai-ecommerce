/**
 * RAMEIN edge entrypoint.
 * Same-origin API routes use a Cloudflare service binding to FastAPI.
 */
const BACKEND_PATHS = ["/api", "/health", "/ready", "/media"];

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

export default {
  async fetch(request, env) {
    const incoming = new URL(request.url);

    if (isBackendPath(incoming.pathname)) {
      if (!env.BACKEND || typeof env.BACKEND.fetch !== "function") {
        return unavailable();
      }

      try {
        const target = new URL(
          incoming.pathname + incoming.search,
          "https://ramein-api.internal"
        );
        // Clone the incoming request for the service binding. This preserves
        // streamed POST bodies without relying on Node-specific duplex options.
        const upstream = new Request(target, request);
        upstream.headers.set("X-Forwarded-Host", incoming.host);
        upstream.headers.set("X-Forwarded-Proto", "https");
        upstream.headers.delete("host");

        const response = await env.BACKEND.fetch(upstream);
        const responseHeaders = new Headers(response.headers);
        responseHeaders.set("Cache-Control", "no-store");
        responseHeaders.delete("access-control-allow-origin");
        responseHeaders.delete("access-control-allow-credentials");
        return new Response(response.body, {
          status: response.status,
          statusText: response.statusText,
          headers: responseHeaders
        });
      } catch (error) {
        console.error("RAMEIN backend proxy failed", error);
        return unavailable();
      }
    }

    return env.ASSETS.fetch(request);
  }
};
