/**
 * RAMEIN edge entrypoint.
 * Same-origin API routes use a Cloudflare service binding to the FastAPI Worker.
 */
const BACKEND_PATHS = ["/api/", "/health", "/ready", "/media/"];

function isBackendPath(pathname) {
  return BACKEND_PATHS.some((prefix) =>
    pathname === prefix.slice(0, -1) || pathname.startsWith(prefix)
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
      // Use the Cloudflare service binding exclusively. The public
      // workers.dev-to-workers.dev fallback caused inconsistent 404 responses.
      // Reconstruct from a clone so POST login bodies remain readable.
      try {
        if (!env.API) return unavailable();
        const target = new URL(
          incoming.pathname + incoming.search,
          "https://ramein-api.internal"
        );
        const headers = new Headers(request.headers);
        headers.delete("host");
        headers.set("X-Forwarded-Host", incoming.host);
        headers.set("X-Forwarded-Proto", "https");
        const upstream = new Request(target, request.clone());
        const forwarded = new Request(upstream, { headers });
        const response = await env.API.fetch(forwarded);
        const responseHeaders = new Headers(response.headers);
        responseHeaders.set("Cache-Control", "no-store");
        responseHeaders.delete("access-control-allow-origin");
        responseHeaders.delete("access-control-allow-credentials");
        return new Response(response.body, {
          status: response.status,
          statusText: response.statusText,
          headers: responseHeaders
        });
      } catch {
        return unavailable();
      }
    }

    return env.ASSETS.fetch(request);
  }
};
