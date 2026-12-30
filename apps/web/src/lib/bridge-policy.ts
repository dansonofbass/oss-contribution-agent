export const mutationMethods = new Set(["POST", "PUT", "DELETE", "PATCH"]);
const publicPaths = [
  /^health$/,
  /^runtime$/,
  /^session\/logout$/,
  /^auth\/github\/(status|start|device|device\/poll|disconnect)$/,
  /^model-lab\/test$/,
  /^settings$/,
  /^settings\/consent$/,
  /^providers\/status$/,
  /^connections\/(github|groq|gemini|openrouter)(\/test)?$/,
  /^profiles$/,
  /^runs$/,
  /^runs\/[a-f0-9-]{36}(\/(events|event-log|report|pause|cancel|resume|advance))?$/,
  /^issues\/\d+\/evidence$/,
  /^saved-issues(\/\d+(\/recheck)?)?$/,
];

export function permittedPath(path: string): boolean {
  return publicPaths.some((pattern) => pattern.test(path));
}

export function trustedRequest(
  url: string,
  headers: Headers,
  method: string,
  hostedOrigin?: string,
): boolean {
  const target = new URL(url);
  if (hostedOrigin) {
    const configured = new URL(hostedOrigin);
    if (configured.protocol !== "https:" || configured.origin !== hostedOrigin)
      return false;
    if (headers.get("host") !== configured.host) return false;
    const origin = headers.get("origin");
    if (origin && origin !== configured.origin) return false;
    if (headers.get("sec-fetch-site") === "cross-site") return false;
    return (
      !mutationMethods.has(method) ||
      (origin === configured.origin && headers.get("x-oss-agent") === "local")
    );
  }
  if (!["127.0.0.1", "localhost"].includes(target.hostname)) return false;
  // Next may normalize request.url to localhost; validate the original Host separately.
  const host = headers.get("host") ?? target.host;
  if (!/^(127\.0\.0\.1|localhost):3000$/.test(host)) return false;
  const origin = headers.get("origin");
  if (origin && origin !== `http://${host}`) return false;
  if (headers.get("sec-fetch-site") === "cross-site") return false;
  return !mutationMethods.has(method) || headers.get("x-oss-agent") === "local";
}

export function backendOrigin(
  configured = "http://127.0.0.1:8000",
  hosted = false,
): string {
  const url = new URL(configured);
  if (
    (hosted
      ? url.protocol !== "https:" || !url.hostname.endsWith(".vercel.app")
      : url.protocol !== "http:" ||
        !["127.0.0.1", "localhost"].includes(url.hostname)) ||
    url.username ||
    url.password ||
    url.pathname !== "/" ||
    url.search ||
    url.hash
  ) {
    throw new Error("invalid_backend_origin");
  }
  return url.origin;
}
