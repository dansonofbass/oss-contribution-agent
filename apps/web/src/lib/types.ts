import type { components } from "./generated/api";

// FastAPI response models materialize defaults. UI drafts also supply the full model.
type Complete<T> = T extends (infer Item)[]
  ? Complete<Item>[]
  : T extends object
    ? { [Key in keyof T]-?: Complete<Exclude<T[Key], undefined>> }
    : T;

export type Profile = Complete<components["schemas"]["Profile"]>;
export type RunInput = Complete<components["schemas"]["RunInput"]>;
export type RunView = Complete<components["schemas"]["RunView"]>;
export type RunHistory = Complete<components["schemas"]["RunHistoryEntry"]>;
export type Assessment = Complete<components["schemas"]["Assessment"]>;
export type Report = Complete<components["schemas"]["InvestigationReport"]>;
export type Evidence = Complete<components["schemas"]["Source"]>;
export type ProviderStatus = Complete<components["schemas"]["ProviderStatus"]>;
export type ProviderTest = Complete<components["schemas"]["ProviderTest"]>;
export type ModelInfo = Complete<components["schemas"]["ModelInfo"]>;
export type Settings = Complete<components["schemas"]["SettingsView"]>;
export type SavedIssue = Complete<components["schemas"]["SavedIssue"]>;
export type SavedProfile = Complete<components["schemas"]["ProfileEntry"]>;
export type Provider = Complete<components["schemas"]["ProviderName"]>;
export type GitHubIdentity = Complete<components["schemas"]["GitHubIdentity"]>;

export interface ProgressEvent {
  seq: number;
  stage: string;
  status: string;
  at: string;
  detail: string;
}

export const defaultProfile: Profile = {
  request: "Find issues",
  task_types: [],
  proficiency: {},
  years_experience: null,
  time_budget_hours: null,
  ai_policy_preference: "review",
  language: "Python",
  languages: [],
  skills: [],
  frameworks: [],
  interests: [],
  organizations: [],
  repositories: [],
  preferred_countries: [],
  licenses: [],
  labels: [],
  experience: "newcomer",
  max_difficulty: 3,
  min_stars: 100,
  max_stars: null,
  updated_since: null,
  allow_forks: false,
  allow_cla: false,
  allow_dco: true,
  require_tests: true,
};

export const terminalStatuses = new Set([
  "completed",
  "paused",
  "cancelled",
  "failed",
]);
export const stages = [
  "VALIDATE",
  "QUERY_PLAN",
  "REPO_DISCOVERY",
  "ISSUE_DISCOVERY",
  "FILTER_DEDUP",
  "ENRICH",
  "POLICY",
  "CONFLICT",
  "COMMUNITY",
  "RANK",
  "OPTIONAL_LLM",
  "REPORT",
  "AWAIT_SELECTION",
];

export function record(value: unknown): Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {};
}
export function numeric(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}
export function text(value: unknown, fallback = "Unknown"): string {
  return typeof value === "string" && value ? value : fallback;
}
export function dateLabel(value: unknown): string {
  if (typeof value !== "string" || !Number.isFinite(Date.parse(value)))
    return "Unknown";
  return new Date(value).toLocaleString("en-GB", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}
export function safeSourceUrl(value: string): string | undefined {
  try {
    const url = new URL(value);
    return url.protocol === "https:" &&
      ["github.com", "api.github.com"].includes(url.hostname) &&
      !url.username &&
      !url.password
      ? url.href
      : undefined;
  } catch {
    return undefined;
  }
}
export function repositoryUrl(
  repository: string,
  fork = false,
): string | undefined {
  if (
    !/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(repository) ||
    repository.split("/").some((p) => p === "." || p === "..")
  )
    return;
  return `https://github.com/${repository}${fork ? "/fork" : ""}`;
}
export function parseEvent(value: unknown): ProgressEvent | undefined {
  const data = record(value);
  if (
    !Number.isSafeInteger(data.seq) ||
    Number(data.seq) < 1 ||
    !["stage", "status", "at", "detail"].every(
      (key) => typeof data[key] === "string",
    )
  )
    return;
  return data as unknown as ProgressEvent;
}

export const gateLabels: Record<Assessment["gate"], string> = {
  BLOCKED: "Blocked",
  NEEDS_APPROVAL: "Requires approval",
  NEEDS_REVIEW: "Needs review",
  CANDIDATE: "Promising",
};
