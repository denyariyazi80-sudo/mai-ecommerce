/**
 * RAMEIN edge entrypoint.
 * Forward browser API traffic to the configured FastAPI origin. The service
 * binding is retained only as a fallback for network/routing failures.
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

export default {
  async fetch(request, env) {
    const incoming = new URL(request.url);
    if (isBackendPath(incoming.pathname)) {
      const backendOrigin = validBackendOrigin(env.BACKEND_ORIGIN);
      if (backendOrigin) {
        try {
          const response = await fetch(forwardedRequest(request, backendOrigin));
          // Preserve genuine FastAPI responses, especially DB/readiness 503s.
          if (![404, 502, 503, 504].includes(response.status)) {
            return normalizeBackendResponse(response);
          }
          console.error("RAMEIN configured backend returned retryable status", response.status);
        } catch (error) {
          console.error("RAMEIN configured backend request failed", error);
        }
      }

      // Private service binding is a fallback only when the configured origin
      // is absent or cannot route. Do not mask a real upstream 503.
      if (env.API) {
        try {
          const response = await env.API.fetch(
            forwardedRequest(request, "https://ramein-api.internal")
          );
          if (![404, 502, 503, 504].includes(response.status)) {
            return normalizeBackendResponse(response);
          }
          console.error("RAMEIN service binding returned unavailable status", response.status);
        } catch (error) {
          console.error("RAMEIN service binding failed", error);
        }
      }
      return unavailable();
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
