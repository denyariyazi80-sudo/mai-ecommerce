/**
 * RAMEIN edge entrypoint.
 * Route API traffic directly to the canonical public API Worker. This avoids
 * inconsistent service-binding routing between browser sessions/edge locations.
 */
const BACKEND_PATHS = ["/api/", "/health", "/ready", "/media/"];
const BACKEND_ORIGIN = "https://ramein-api.denyariyazi80.workers.dev";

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

function forwardedRequest(request) {
  const incoming = new URL(request.url);
  const headers = new Headers(request.headers);
  headers.delete("host");
  headers.set("X-Forwarded-Host", incoming.host);
  headers.set("X-Forwarded-Proto", "https");
  const upstream = new Request(new URL(incoming.pathname + incoming.search, BACKEND_ORIGIN), request.clone());
  return new Request(upstream, { headers });
}

export default {
  async fetch(request, env) {
    const incoming = new URL(request.url);
    if (isBackendPath(incoming.pathname)) {
      try {
        const response = await fetch(forwardedRequest(request));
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
        console.error("RAMEIN canonical API Worker request failed", error);
        return unavailable();
      }
    }

    const assetResponse = await env.ASSETS.fetch(request);
    // Ensure browser sessions receive the latest HTML entrypoint after deploy.
    const contentType = assetResponse.headers.get("content-type") || "";
    if (contentType.includes("text/html")) {
      const headers = new Headers(assetResponse.headers);
      headers.set("Cache-Control", "no-store, max-age=0, must-revalidate");
      headers.set("CDN-Cache-Control", "no-store");
      return new Response(assetResponse.body, {
        status: assetResponse.status,
        statusText: assetResponse.statusText,
        headers
      });
    }
    return assetResponse;
  }
};
