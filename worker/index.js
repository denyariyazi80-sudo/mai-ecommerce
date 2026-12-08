/**
 * RAMEIN edge entrypoint.
 * Same-origin API routes are proxied to FastAPI; all other requests use Vite assets.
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
      if (!env.BACKEND_ORIGIN) return unavailable();

      let backend;
      try {
        backend = new URL(env.BACKEND_ORIGIN);
      } catch {
        return unavailable();
      }

      if (backend.protocol !== "https:" || backend.username || backend.password ||
          backend.pathname !== "/" || backend.search || backend.hash) {
        return unavailable();
      }

      const target = new URL(incoming.pathname + incoming.search, backend.origin);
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
          // Required by Node's Fetch implementation for streamed request bodies;
          // harmless in the Cloudflare Workers runtime.
          ...(hasBody ? { duplex: "half" } : {}),
          redirect: "manual"
        });
        const response = await fetch(upstream);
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
