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
      // Service bindings route directly to the named Worker and avoid a public
      // workers.dev-to-workers.dev subrequest, which can return Cloudflare 404.
      const target = new URL(incoming.pathname + incoming.search, "https://ramein-api.internal");
      const headers = new Headers(request.headers);
      headers.delete("host");
      headers.set("X-Forwarded-Host", incoming.host);
      headers.set("X-Forwarded-Proto", "https");

      try {
        const hasBody = !["GET", "HEAD"].includes(request.method);
        // Keep independent body streams: a service-binding attempt may consume
        // its request body before returning 404/5xx, but fallback still needs
        // the exact original login payload.
        const serviceBody = hasBody ? request.clone().body : undefined;
        const fallbackBody = hasBody ? request.clone().body : undefined;
        const upstream = new Request(target, {
          method: request.method,
          headers,
          body: serviceBody,
          ...(hasBody ? { duplex: "half" } : {}),
          redirect: "manual"
        });

        let response;
        try {
          response = env.API
            ? await env.API.fetch(upstream)
            : null;
        } catch {
          response = null;
        }

        // A Cloudflare service-binding 404/5xx can be an edge routing error,
        // not the FastAPI response. Retry against the configured public API.
        if (!response || response.status === 404 || response.status >= 500) {
          const backendOrigin = env.BACKEND_ORIGIN;
          if (!backendOrigin) return unavailable();
          const origin = new URL(backendOrigin);
          if (origin.protocol !== "https:") return unavailable();
          const fallbackUrl = new URL(incoming.pathname + incoming.search, origin);
          const fallbackRequest = new Request(fallbackUrl, {
            method: request.method,
            headers,
            body: fallbackBody,
            ...(hasBody ? { duplex: "half" } : {}),
            redirect: "manual"
          });
          response = await fetch(fallbackRequest);
        }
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
