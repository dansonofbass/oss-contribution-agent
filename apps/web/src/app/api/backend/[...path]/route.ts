import {
  backendOrigin,
  mutationMethods,
  permittedPath,
  trustedRequest,
} from "@/lib/bridge-policy";
import { createHmac } from "node:crypto";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

async function proxy(
  request: Request,
  context: { params: Promise<{ path: string[] }> },
) {
  const hosted = process.env.FIELDWORK_MODE === "hosted";
  const appOrigin = hosted ? process.env.APP_BASE_URL : undefined;
  const bridge = process.env.FIELDWORK_BRIDGE_SECRET;
  if (
    hosted &&
    (!appOrigin || !bridge || bridge.length < 32 || !process.env.OSS_API_ORIGIN)
  ) {
    return Response.json(
      { error: "hosted_configuration_required" },
      { status: 503 },
    );
  }
  if (
    !trustedRequest(request.url, request.headers, request.method, appOrigin)
  ) {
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
  headers.set(
    "Origin",
    appOrigin ?? `http://${request.headers.get("host") ?? url.host}`,
  );
  if (mutationMethods.has(request.method)) headers.set("X-OSS-Agent", "local");
  headers.set("Content-Type", "application/json");
  const cursor = request.headers.get("last-event-id");
  if (cursor && /^\d+$/.test(cursor)) headers.set("Last-Event-ID", cursor);
  const idempotency = request.headers.get("idempotency-key");
  if (idempotency && /^[\w-]{16,128}$/.test(idempotency))
    headers.set("Idempotency-Key", idempotency);
  let body: string | undefined;
  if (mutationMethods.has(request.method)) {
    const length = Number(request.headers.get("content-length") ?? 0);
    if (length > 32768)
      return Response.json({ error: "request_too_large" }, { status: 413 });
    const reader = request.body?.getReader();
    const chunks: Uint8Array[] = [];
    let size = 0;
    if (reader)
      while (true) {
        const part = await reader.read();
        if (part.done) break;
        size += part.value.byteLength;
        if (size > 32768) {
          await reader.cancel();
          return Response.json({ error: "request_too_large" }, { status: 413 });
        }
        chunks.push(part.value);
      }
    body = Buffer.concat(chunks).toString("utf8");
  }
  try {
    const origin = backendOrigin(process.env.OSS_API_ORIGIN, hosted);
    let createdSession: string | undefined;
    if (hosted && bridge) {
      headers.set("X-Fieldwork-Bridge", bridge);
      headers.set(
        "X-Fieldwork-Client",
        createHmac("sha256", bridge)
          .update(
            request.headers.get("x-forwarded-for")?.split(",")[0] ?? "unknown",
          )
          .digest("hex"),
      );
      const cookie = request.headers
        .get("cookie")
        ?.match(
          /(?:^|;\s*)__Host-fieldwork=([A-Za-z0-9_-]{32,128})(?:;|$)/,
        )?.[1];
      if (cookie) headers.set("X-Fieldwork-Session", cookie);
      else {
        const session = await fetch(`${origin}/session`, {
          method: "POST",
          headers,
          cache: "no-store",
          redirect: "manual",
        });
        if (!session.ok)
          return Response.json(
            { error: "session_unavailable" },
            { status: session.status },
          );
        const value: { token?: string } = await session.json();
        if (!value.token || !/^[A-Za-z0-9_-]{32,128}$/.test(value.token))
          throw new Error("invalid_session");
        createdSession = value.token;
        headers.set("X-Fieldwork-Session", value.token);
      }
    }
    const upstream = await fetch(`${origin}/${pathname}${url.search}`, {
      method: request.method,
      headers,
      body: body || undefined,
      cache: "no-store",
      redirect: "manual",
      signal: request.signal,
    });
    if (upstream.status >= 300 && upstream.status < 400) {
      return Response.json(
        { error: "upstream_redirect_denied" },
        { status: 502 },
      );
    }
    const outgoingHeaders = new Headers({
      "Content-Type":
        upstream.headers.get("content-type") ?? "application/json",
      "Cache-Control": "no-store",
      "X-Accel-Buffering": "no",
    });
    if (createdSession)
      outgoingHeaders.set(
        "Set-Cookie",
        `__Host-fieldwork=${createdSession}; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=86400`,
      );
    if (pathname === "session/logout")
      outgoingHeaders.set(
        "Set-Cookie",
        "__Host-fieldwork=; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=0",
      );
    if (upstream.status === 401)
      outgoingHeaders.set(
        "Set-Cookie",
        "__Host-fieldwork=; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=0",
      );
    const retryAfter = upstream.headers.get("retry-after");
    if (retryAfter && /^\d+$/.test(retryAfter))
      outgoingHeaders.set("Retry-After", retryAfter);
    return new Response(upstream.body, {
      status: upstream.status,
      headers: outgoingHeaders,
    });
  } catch {
    return Response.json({ error: "backend_offline" }, { status: 503 });
  }
}

export { proxy as GET, proxy as POST, proxy as PUT, proxy as DELETE };
