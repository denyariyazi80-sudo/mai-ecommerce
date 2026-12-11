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
        if (env.API && typeof env.API.fetch === "function") {
          response = await env.API.fetch(upstream);
        } else {
          // Backward-compatible fallback for deployments before service binding exists.
          if (!env.BACKEND_ORIGIN) return unavailable();
          const backend = new URL(env.BACKEND_ORIGIN);
          if (backend.protocol !== "https:" || backend.username || backend.password ||
              backend.pathname !== "/" || backend.search || backend.hash) return unavailable();
          const fallback = new Request(new URL(incoming.pathname + incoming.search, backend.origin), upstream);
          response = await fetch(fallback);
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
