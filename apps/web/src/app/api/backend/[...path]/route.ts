import {
  backendOrigin,
  mutationMethods,
  permittedPath,
  trustedRequest,
} from "@/lib/bridge-policy";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

async function proxy(
  request: Request,
  context: { params: Promise<{ path: string[] }> },
) {
  if (!trustedRequest(request.url, request.headers, request.method)) {
    return Response.json({ error: "origin_or_header_denied" }, { status: 403 });
  }
  const { path } = await context.params;
  const pathname = path.join("/");
  if (!permittedPath(pathname))
    return Response.json({ error: "route_not_found" }, { status: 404 });
  const url = new URL(request.url);
  const headers = new Headers({
    Accept: request.headers.get("accept") ?? "application/json",
  });
  headers.set("Origin", `http://${request.headers.get("host") ?? url.host}`);
  if (mutationMethods.has(request.method)) headers.set("X-OSS-Agent", "local");
  headers.set("Content-Type", "application/json");
  const cursor = request.headers.get("last-event-id");
  if (cursor && /^\d+$/.test(cursor)) headers.set("Last-Event-ID", cursor);
  let body: string | undefined;
  if (mutationMethods.has(request.method)) {
    const length = Number(request.headers.get("content-length") ?? 0);
    if (length > 32768)
      return Response.json({ error: "request_too_large" }, { status: 413 });
    body = await request.text();
    if (body.length > 32768)
      return Response.json({ error: "request_too_large" }, { status: 413 });
  }
  try {
    const upstream = await fetch(
      `${backendOrigin(process.env.OSS_API_ORIGIN)}/${pathname}${url.search}`,
      {
        method: request.method,
        headers,
        body: body || undefined,
        cache: "no-store",
        redirect: "manual",
        signal: request.signal,
      },
    );
    if (upstream.status >= 300 && upstream.status < 400) {
      return Response.json(
        { error: "upstream_redirect_denied" },
        { status: 502 },
      );
    }
    return new Response(upstream.body, {
      status: upstream.status,
      headers: {
        "Content-Type":
          upstream.headers.get("content-type") ?? "application/json",
        "Cache-Control": "no-store",
        "X-Accel-Buffering": "no",
      },
    });
  } catch {
    return Response.json({ error: "backend_offline" }, { status: 503 });
  }
}

export { proxy as GET, proxy as POST, proxy as PUT, proxy as DELETE };
