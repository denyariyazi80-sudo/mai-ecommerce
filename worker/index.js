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
        const upstream = new Request(target, {
          method: request.method,
          headers,
          body: hasBody ? request.body : undefined,
          ...(hasBody ? { duplex: "half" } : {}),
          redirect: "manual"
        });
        let response;
        // Clone before the first upstream fetch so POST bodies remain available
        // if a service binding returns a gateway/server error.
        const fallbackRequest = upstream.clone();
        const fetchFallback = async () => {
          // Use the public API origin only when the service binding is unavailable.
          if (!env.BACKEND_ORIGIN) throw new Error("Backend origin is not configured");
          const backend = new URL(env.BACKEND_ORIGIN);
          if (backend.protocol !== "https:" || backend.username || backend.password ||
              backend.pathname !== "/" || backend.search || backend.hash) {
            throw new Error("Backend origin is invalid");
          }
          const fallback = new Request(new URL(incoming.pathname + incoming.search, backend.origin), fallbackRequest);
          return fetch(fallback);
        };

        if (env.API && typeof env.API.fetch === "function") {
          try {
            response = await env.API.fetch(upstream);
            if (response.status >= 500 || response.status === 404) {
              // A stale or misrouted service binding can return a Cloudflare
              // 404 even while the public API is healthy. Retry the configured
              // public API origin; its real response (including a real 404)
              // is returned unchanged.
              response = await fetchFallback();
            }
          } catch {
            // A stale/misconfigured service binding must not block the healthy
            // public API origin configured for this Worker.
            response = await fetchFallback();
          }
        } else {
          response = await fetchFallback();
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
