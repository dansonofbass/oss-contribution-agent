import type {
  Assessment,
  Evidence,
  Profile,
  Provider,
  ProviderStatus,
  ProviderTest,
  Report,
  RunHistory,
  RunInput,
  RunView,
  SavedIssue,
  SavedProfile,
  Settings,
  GitHubIdentity,
} from "./types";

export class ApiError extends Error {
  constructor(
    public code: string,
    public status: number,
    public retryAfter: number | null = null,
  ) {
    super(code);
    this.name = "ApiError";
  }
}
export async function request<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.method && init.method !== "GET") {
    headers.set("X-OSS-Agent", "local");
    headers.set("Content-Type", "application/json");
  }
  let response: Response;
  try {
    response = await fetch(`/api/backend/${path}`, {
      ...init,
      headers,
      cache: "no-store",
    });
  } catch {
    throw new ApiError("backend_offline", 0);
  }
  if (!response.ok) {
    let code = "request_failed";
    try {
      const data = await response.json();
      if (typeof data.error === "string") code = data.error;
      else if (typeof data.detail === "string") code = data.detail;
    } catch {
      /* No raw response bodies enter UI errors. */
    }
    const retry = response.headers.get("retry-after");
    if (response.status === 401 && typeof window !== "undefined")
      window.dispatchEvent(new Event("fieldwork:session-expired"));
    throw new ApiError(
      code,
      response.status,
      retry && /^\d+$/.test(retry) ? Number(retry) : null,
    );
  }
  return response.json() as Promise<T>;
}

export const api = {
  runtime: () =>
    request<{
      mode: "hosted" | "local";
      execution: string;
      github_app_configured: boolean;
    }>("runtime"),
  githubIdentity: () => request<GitHubIdentity>("auth/github/status"),
  health: async () => {
    const result = await request<{ status: string }>("health");
    if (result.status !== "ok")
      throw new ApiError("hosted_configuration_required", 503);
    return result;
  },
  runs: () => request<RunHistory[]>("runs"),
  run: (id: string) => request<RunView>(`runs/${encodeURIComponent(id)}`),
  report: (id: string) =>
    request<Report>(`runs/${encodeURIComponent(id)}/report`),
  start: (body: RunInput) =>
    request<{ id: string; status: "queued" }>("runs", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  control: (
    id: string,
    action: "cancel" | "pause" | "resume",
    budget?: number,
  ) =>
    request<RunView>(`runs/${id}/${action}`, {
      method: "POST",
      body: JSON.stringify(budget ? { request_budget: budget } : {}),
    }),
  evidence: (run: string, issue: number) =>
    request<Evidence[]>(
      `issues/${issue}/evidence?run_id=${encodeURIComponent(run)}`,
    ),
  profiles: () => request<SavedProfile[]>("profiles"),
  saveProfile: (profile: Profile) =>
    request<{ id: string }>("profiles", {
      method: "POST",
      body: JSON.stringify(profile),
    }),
  saved: () => request<SavedIssue[]>("saved-issues"),
  saveIssue: (run: string, issue: number) =>
    request<{ assessment: Assessment }>(`saved-issues/${issue}`, {
      method: "PUT",
      body: JSON.stringify({ run_id: run }),
    }),
  unsaveIssue: (issue: number) =>
    request("saved-issues/" + issue, { method: "DELETE" }),
  providers: () => request<ProviderStatus[]>("providers/status"),
  test: (provider: Provider) =>
    request<ProviderTest>(`connections/${provider}/test`, { method: "POST" }),
  disconnect: (provider: Provider) =>
    request(`connections/${provider}`, { method: "DELETE" }),
  settings: () => request<Settings>("settings"),
  consent: (allowed: boolean) =>
    request<Settings>("settings/consent", {
      method: "PUT",
      body: JSON.stringify({ allow_online_public_code: allowed }),
    }),
};

export function errorMessage(error: unknown): string {
  if (!(error instanceof ApiError))
    return "Something interrupted this request. Try again.";
  if (error.code === "backend_offline" || error.status === 0)
    return "Backend offline. Retry in a moment. If you are running locally, check that the API is running.";
  if (error.status === 403)
    return "Request denied by origin or permission checks. Use the configured application address.";
  if (error.status === 401)
    return "Your session expired. Reload to start a new private session.";
  if (error.code === "hosted_configuration_required")
    return "Hosted configuration is incomplete. Check the deployment runbook; local credentials will not be used.";
  if (error.status === 422)
    return "Check your profile values, supported filters and input limits. Secrets do not belong in a search request.";
  if (error.code.includes("quota") || error.status === 429)
    return error.retryAfter
      ? `Rate limit reached. Wait at least ${error.retryAfter} seconds before retrying.`
      : "Quota exhausted. Wait for the reported reset before resuming; credentials will not be rotated.";
  if (error.code.includes("auth") || error.code === "connection_missing")
    return "Connection unavailable. Check or replace your credential in Connections.";
  if (error.code.includes("transition"))
    return "The run changed or its retry time has not arrived. Refresh its current status before trying again.";
  if (error.status === 404)
    return "This local record could not be found. Choose an existing investigation from History.";
  if (error.code === "report_not_ready")
    return "The report is not ready yet. Progress and partial evidence remain available.";
  return "The request could not complete. Your existing reports are preserved. Refresh and try again.";
}
