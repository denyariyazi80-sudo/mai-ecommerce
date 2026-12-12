/**
 * RAMEIN edge entrypoint.
 * Prefer the private Cloudflare service binding for the API. Use the public
 * API hostname only as a fallback if the service binding cannot route.
 */
const BACKEND_PATHS = ["/api/", "/health", "/ready", "/media/"];
const PUBLIC_BACKEND_ORIGIN = "https://ramein-api.denyariyazi80.workers.dev";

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

function forwardedRequest(request, target) {
  const incoming = new URL(request.url);
  const headers = new Headers(request.headers);
  headers.delete("host");
  headers.set("X-Forwarded-Host", incoming.host);
  headers.set("X-Forwarded-Proto", "https");
  const upstream = new Request(new URL(incoming.pathname + incoming.search, target), request.clone());
  return new Request(upstream, { headers });
}

function normalizeBackendResponse(response) {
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
      if (env.API) {
        try {
          const response = await env.API.fetch(
            forwardedRequest(request, "https://ramein-api.internal")
          );
          // A real FastAPI response (including 401/422) is authoritative.
          if (![404, 502, 503, 504].includes(response.status)) {
            return normalizeBackendResponse(response);
          }
          console.error("RAMEIN service binding returned upstream status", response.status);
        } catch (error) {
          console.error("RAMEIN service binding failed", error);
        }
      }

      try {
        const response = await fetch(forwardedRequest(request, PUBLIC_BACKEND_ORIGIN));
        // Do not disguise Cloudflare's placeholder 404 as a FastAPI response.
        if (response.status === 404) {
          console.error("RAMEIN public API Worker returned 404; private binding was unavailable");
          return unavailable();
        }
        return normalizeBackendResponse(response);
      } catch (error) {
        console.error("RAMEIN public API fallback failed", error);
        return unavailable();
      }
    }

    const assetResponse = await env.ASSETS.fetch(request);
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
