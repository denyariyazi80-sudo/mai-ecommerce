/**
 * RAMEIN edge entrypoint.
 * Same-origin API routes prefer the Cloudflare service binding and fall back
 * to the public backend Worker endpoint if the binding is unavailable.
 */
const BACKEND_PATHS = ["/api", "/health", "/ready", "/media"];
const BACKEND_ORIGIN = "https://ramein-api.denyariyazi80.workers.dev";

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

function makeUpstreamRequest(target, request, incoming) {
  const upstream = new Request(target, request);
  upstream.headers.set("X-Forwarded-Host", incoming.host);
  upstream.headers.set("X-Forwarded-Proto", "https");
  upstream.headers.delete("host");
  return upstream;
}

function noStore(response) {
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
      const pathAndQuery = incoming.pathname + incoming.search;
      const serviceTarget = new URL(pathAndQuery, "https://ramein-api.internal");
      const publicTarget = new URL(pathAndQuery, BACKEND_ORIGIN);
      let serviceError;

      if (env.BACKEND && typeof env.BACKEND.fetch === "function") {
        try {
          const serviceResponse = await env.BACKEND.fetch(
            makeUpstreamRequest(serviceTarget, request.clone(), incoming)
          );
          // A misrouted service binding can return Cloudflare's HTML 404 page
          // instead of throwing. Treat that as a binding failure and retry the
          // same request against the known public FastAPI Worker.
          const isHtmlNotFound = serviceResponse.status === 404 &&
            (serviceResponse.headers.get("content-type") || "").includes("text/html");
          if (!isHtmlNotFound) return noStore(serviceResponse);
          console.error("RAMEIN service binding returned an HTML 404; trying public backend fallback");
        } catch (error) {
          serviceError = error;
          console.error("RAMEIN service binding request failed; trying public backend fallback", error);
        }
      } else {
        console.error("RAMEIN BACKEND service binding is missing; trying public backend fallback");
      }

      // Fallback keeps login and other API calls available if the service
      // binding is misconfigured or temporarily unavailable in production.
      try {
        const fallbackRequest = makeUpstreamRequest(publicTarget, request.clone(), incoming);
        return noStore(await fetch(fallbackRequest));
      } catch (fallbackError) {
        console.error("RAMEIN public backend fallback failed", {
          serviceError: serviceError ? String(serviceError) : "binding unavailable",
          fallbackError
        });
        return unavailable();
      }
    }

    return env.ASSETS.fetch(request);
  }
};
