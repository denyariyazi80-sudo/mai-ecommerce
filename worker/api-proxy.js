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

function unavailable() {
  return Response.json(
    { detail: "Backend RAMEIN belum tersedia. Silakan hubungi administrator." },
    { status: 503, headers: { "Cache-Control": "no-store" } }
  );
}

export default {
  async fetch(request, env) {
    const origin = validBackendOrigin(env.BACKEND_ORIGIN);
    if (!origin) {
      console.error("RAMEIN API proxy is missing a valid BACKEND_ORIGIN");
      return unavailable();
    }

    const incoming = new URL(request.url);
    const headers = new Headers(request.headers);
    headers.delete("host");
    headers.set("X-Forwarded-Host", incoming.host);
    headers.set("X-Forwarded-Proto", "https");
    const init = { method: request.method, headers, redirect: "manual" };
    if (request.method !== "GET" && request.method !== "HEAD") {
      init.body = await request.arrayBuffer();
    }

    try {
      const target = new URL(incoming.pathname + incoming.search, origin);
      const upstream = await fetch(new Request(target, init));
      const responseHeaders = new Headers(upstream.headers);
      responseHeaders.set("Cache-Control", "no-store");
      responseHeaders.delete("access-control-allow-origin");
      responseHeaders.delete("access-control-allow-credentials");
      return new Response(upstream.body, {
        status: upstream.status,
        statusText: upstream.statusText,
        headers: responseHeaders
      });
    } catch (error) {
      console.error("RAMEIN API upstream request failed", error);
      return unavailable();
    }
  }
};
