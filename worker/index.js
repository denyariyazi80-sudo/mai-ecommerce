/**
 * RAMEIN edge entrypoint.
 * Same-origin API routes prefer the Cloudflare service binding and use the
 * configured public API Worker as a resilience fallback when the binding fails.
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
  return new Request(new URL(incoming.pathname + incoming.search, target), request.clone()).method === request.method
    ? new Request(new Request(new URL(incoming.pathname + incoming.search, target), request.clone()), { headers })
    : unavailable();
}

export default {
  async fetch(request, env) {
    const incoming = new URL(request.url);

    if (isBackendPath(incoming.pathname)) {
      // Keep the incoming request body untouched for POST login and uploads.
      if (env.API) {
        try {
          const response = await env.API.fetch(
            forwardedRequest(request, "https://ramein-api.internal")
          );
          // Only retry through the public API worker for upstream gateway errors.
          if (![502, 503, 504].includes(response.status)) {
            const responseHeaders = new Headers(response.headers);
            responseHeaders.set("Cache-Control", "no-store");
            responseHeaders.delete("access-control-allow-origin");
            responseHeaders.delete("access-control-allow-credentials");
            return new Response(response.body, {
              status: response.status,
              statusText: response.statusText,
              headers: responseHeaders
            });
          }
        } catch (error) {
          console.error("RAMEIN service binding failed; trying public API fallback", error);
        }
      }

      // Resilience fallback: use the public API Worker only if the internal
      // service binding is unavailable. Preserve method, headers, query and body.
      try {
        const backendOrigin = env.BACKEND_ORIGIN;
        if (!backendOrigin) return unavailable();
        const target = new URL(backendOrigin);
        if (target.protocol !== "https:" || target.hostname !== "ramein-api.denyariyazi80.workers.dev") {
          return unavailable();
        }
        const response = await fetch(forwardedRequest(request, target.origin));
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
        console.error("RAMEIN public API fallback failed", error);
        return unavailable();
      }
    }

    return env.ASSETS.fetch(request);
  }
};
