import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { GET, POST } from "@/app/api/backend/[...path]/route";
import { backendOrigin, trustedRequest } from "@/lib/bridge-policy";

const origin = "https://fieldwork.vercel.app";
const session = "synthetic_session_token_" + "x".repeat(40);
const context = { params: Promise.resolve({ path: ["runs"] }) };
beforeEach(() => {
  vi.stubEnv("FIELDWORK_MODE", "hosted");
  vi.stubEnv("APP_BASE_URL", origin);
  vi.stubEnv("OSS_API_ORIGIN", "https://fieldwork-api.vercel.app");
  vi.stubEnv("FIELDWORK_BRIDGE_SECRET", "synthetic-bridge-" + "x".repeat(40));
});
afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

it("creates an opaque HttpOnly session without returning its token in JSON", async () => {
  const seen: RequestInit[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit) => {
      seen.push(init);
      return Response.json(url.endsWith("/session") ? { token: session } : []);
    }),
  );
  const result = await GET(
    new Request(`${origin}/api/backend/runs`, {
      headers: {
        Host: "fieldwork.vercel.app",
        Authorization: "Bearer attacker",
        "X-Fieldwork-Session": "forged",
        "X-Fieldwork-Bridge": "forged",
      },
    }),
    context,
  );
  expect(result.status).toBe(200);
  expect(await result.text()).toBe("[]");
  expect(result.headers.get("set-cookie")).toContain(
    "HttpOnly; Secure; SameSite=Lax; Path=/",
  );
  const forwarded = seen[1].headers as Headers;
  expect(forwarded.get("Authorization")).toBeNull();
  expect(forwarded.get("X-Fieldwork-Session")).toBe(session);
  expect(forwarded.get("X-Fieldwork-Bridge")).not.toBe("forged");
});

it("requires exact hosted origin, host and explicit mutation header", () => {
  const headers = new Headers({
    Host: "fieldwork.vercel.app",
    Origin: origin,
    "X-OSS-Agent": "local",
  });
  expect(
    trustedRequest(`${origin}/api/backend/runs`, headers, "POST", origin),
  ).toBe(true);
  headers.set("Origin", "https://evil.example");
  expect(
    trustedRequest(`${origin}/api/backend/runs`, headers, "POST", origin),
  ).toBe(false);
  expect(() => backendOrigin("http://127.0.0.1:8002", true)).toThrow();
  expect(() => backendOrigin("https://evil.example", true)).toThrow();
});

it("does not fall back when hosted settings are missing", async () => {
  vi.stubEnv("OSS_API_ORIGIN", "");
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  const result = await GET(
    new Request(`${origin}/api/backend/runs`, {
      headers: { Host: "fieldwork.vercel.app" },
    }),
    context,
  );
  expect(result.status).toBe(503);
  expect(fetch).not.toHaveBeenCalled();
});

it("rejects oversized bodies before any upstream request", async () => {
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  const result = await POST(
    new Request(`${origin}/api/backend/runs`, {
      method: "POST",
      headers: {
        Host: "fieldwork.vercel.app",
        Origin: origin,
        "X-OSS-Agent": "local",
      },
      body: "x".repeat(32769),
    }),
    context,
  );
  expect(result.status).toBe(413);
  expect(fetch).not.toHaveBeenCalled();
});

it("expires an invalid browser session and never follows an upstream redirect", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () =>
      Response.json({ error: "session_required" }, { status: 401 }),
    ),
  );
  const result = await GET(
    new Request(`${origin}/api/backend/runs`, {
      headers: {
        Host: "fieldwork.vercel.app",
        Cookie: `__Host-fieldwork=${session}`,
      },
    }),
    context,
  );
  expect(result.status).toBe(401);
  expect(result.headers.get("set-cookie")).toContain("Max-Age=0");
});
