/**
 * RAMEIN public edge Worker.
 * Browser traffic stays on the Cloudflare origin; API requests use the private
 * service binding to ramein-api, with an optional HTTPS origin as fallback.
 */
const BACKEND_PATHS = ["/api/", "/health", "/ready", "/media/"];

function isBackendPath(pathname) {
  return BACKEND_PATHS.some((prefix) => pathname === prefix.slice(0, -1) || pathname.startsWith(prefix));
}

function unavailable() {
  return Response.json(
    { detail: "Layanan RAMEIN sedang tidak tersedia. Silakan coba kembali." },
    { status: 503, headers: { "Cache-Control": "no-store" } }
  );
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

async function forwardedRequest(request, target, incoming) {
  const headers = new Headers(request.headers);
  headers.delete("host");
  headers.set("X-Forwarded-Host", incoming.host);
  headers.set("X-Forwarded-Proto", "https");
  const init = { method: request.method, headers, redirect: request.redirect };
  if (request.method !== "GET" && request.method !== "HEAD") {
    init.body = await request.arrayBuffer();
  }
  return new Request(new URL(incoming.pathname + incoming.search, target), init);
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
      let retryPublicApi = false;
      // Service binding avoids a public workers.dev subrequest between Workers.
      if (env.API) {
        try {
          const response = await env.API.fetch(
            await forwardedRequest(request.clone(), "https://ramein-api.internal", incoming)
          );
          const contentType = response.headers.get("content-type") || "";
          if (!(response.status === 404 && contentType.includes("text/html"))) {
            // A service-binding invocation can occasionally surface a transient
            // upstream 5xx even while the public API Worker is healthy. Retry
            // those transient failures through the existing public API Worker.
            if (![502, 503, 504].includes(response.status)) {
              return normalizeBackendResponse(response);
            }
            console.error("RAMEIN API service binding returned a transient 5xx; trying public API Worker fallback");
            retryPublicApi = true;
          } else {
            console.error("RAMEIN API service binding returned an HTML 404");
          }
        } catch (error) {
          console.error("RAMEIN API service binding failed", error);
        }
      }

      // Optional direct-origin fallback; configure only with the actual HTTPS
      // backend origin, never the public RAMEIN URL itself.
      const backendOrigin = validBackendOrigin(env.BACKEND_ORIGIN) ||
        (retryPublicApi ? "https://ramein-api.denyariyazi80.workers.dev" : null);
      if (backendOrigin) {
        // Retry only idempotent reads and login. Never replay registration,
        // checkout, payment, payout, or other state-changing POST requests.
        const retrySafe =
          request.method === "GET" ||
          request.method === "HEAD" ||
          request.method === "OPTIONS" ||
          (request.method === "POST" && incoming.pathname === "/api/v1/auth/login");
        const attempts = retrySafe ? 3 : 1;
        for (let attempt = 1; attempt <= attempts; attempt += 1) {
          try {
            const response = await fetch(
              await forwardedRequest(request.clone(), backendOrigin, incoming)
            );
            if (![502, 503, 504].includes(response.status) || attempt === attempts) {
              return normalizeBackendResponse(response);
            }
            console.error(`RAMEIN API fallback returned HTTP ${response.status}; retry ${attempt}/${attempts}`);
          } catch (error) {
            console.error(`RAMEIN direct backend fallback failed (attempt ${attempt}/${attempts})`, error);
            if (attempt === attempts) break;
          }
          await new Promise((resolve) => setTimeout(resolve, attempt * 700));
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
