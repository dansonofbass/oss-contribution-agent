import { cookies } from "next/headers";
import { backendOrigin } from "@/lib/bridge-policy";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export async function GET(request: Request) {
  const origin = process.env.APP_BASE_URL;
  const secret = process.env.FIELDWORK_BRIDGE_SECRET;
  if (process.env.FIELDWORK_MODE !== "hosted" || !origin || !secret)
    return Response.json(
      { error: "github_app_not_configured" },
      { status: 503 },
    );
  const target = new URL(origin);
  if (
    target.protocol !== "https:" ||
    request.headers.get("host") !== target.host
  )
    return Response.json({ error: "host_denied" }, { status: 403 });
  const url = new URL(request.url);
  const code = url.searchParams.get("code");
  const state = url.searchParams.get("state");
  const session = (await cookies()).get("__Host-fieldwork")?.value;
  if (!code || code.length > 512 || !state || state.length > 256 || !session)
    return Response.redirect(`${origin}/settings?authorization=failed`, 303);
  try {
    const response = await fetch(
      `${backendOrigin(process.env.OSS_API_ORIGIN, true)}/auth/github/callback`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Origin: origin,
          "X-Fieldwork-Bridge": secret,
          "X-Fieldwork-Session": session,
        },
        body: JSON.stringify({ code, state }),
        cache: "no-store",
        redirect: "manual",
      },
    );
    if (!response.ok) throw new Error("authorization_failed");
    const data: { session_token?: string } = await response.json();
    if (
      !data.session_token ||
      !/^[A-Za-z0-9_-]{32,128}$/.test(data.session_token)
    )
      throw new Error("invalid_session");
    return new Response(null, {
      status: 303,
      headers: {
        Location: `${origin}/settings?authorization=connected`,
        "Cache-Control": "no-store",
        "Set-Cookie": `__Host-fieldwork=${data.session_token}; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=86400`,
      },
    });
  } catch {
    return Response.redirect(`${origin}/settings?authorization=failed`, 303);
  }
}
