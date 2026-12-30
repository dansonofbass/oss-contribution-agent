import { describe, expect, it } from "vitest";
import {
  backendOrigin,
  permittedPath,
  trustedRequest,
} from "@/lib/bridge-policy";
import { parseEvent, safeSourceUrl } from "@/lib/types";
import { filterAssessments, sortAssessments } from "@/lib/results";
import type { Assessment } from "@/lib/types";
import { normalizedTags } from "@/lib/profile";
import { ApiError, errorMessage } from "@/lib/api";

describe("local API boundary", () => {
  it("accepts a normalized Next URL only with the matching trusted original Host", () => {
    expect(
      trustedRequest(
        "http://localhost:3000/api/backend/runs",
        new Headers({
          Host: "127.0.0.1:3000",
          Origin: "http://127.0.0.1:3000",
          "X-OSS-Agent": "local",
        }),
        "POST",
      ),
    ).toBe(true);
    expect(
      trustedRequest(
        "http://localhost:3000/api/backend/runs",
        new Headers({ Host: "evil.test:3000", "X-OSS-Agent": "local" }),
        "POST",
      ),
    ).toBe(false);
  });
  it.each([
    "http://169.254.169.254",
    "https://example.test",
    "http://user:password@localhost:8000",
    "http://127.0.0.1:8000/path",
  ])("rejects arbitrary backend destination %s", (url) => {
    expect(() => backendOrigin(url)).toThrow();
  });
  it("permits only defined paths and trusted local mutations", () => {
    expect(permittedPath("saved-issues/101")).toBe(true);
    expect(permittedPath("connections/openrouter/test")).toBe(true);
    expect(permittedPath("../connections/openrouter")).toBe(false);
    expect(permittedPath("https://evil.test")).toBe(false);
    expect(
      trustedRequest(
        "http://127.0.0.1:3000/api/backend/runs",
        new Headers({ "X-OSS-Agent": "local", Origin: "https://evil.test" }),
        "POST",
      ),
    ).toBe(false);
    expect(
      trustedRequest(
        "http://127.0.0.1:3000/api/backend/runs",
        new Headers(),
        "POST",
      ),
    ).toBe(false);
    expect(
      trustedRequest(
        "http://127.0.0.1:3000/api/backend/runs",
        new Headers({
          "X-OSS-Agent": "local",
          Origin: "http://127.0.0.1:3000",
        }),
        "POST",
      ),
    ).toBe(true);
  });
});

describe("evidence and state interpretation", () => {
  it("rejects unsafe external links and malformed SSE payloads", () => {
    expect(safeSourceUrl("javascript:alert(1)")).toBeUndefined();
    expect(safeSourceUrl("https://evil.test/policy")).toBeUndefined();
    expect(
      safeSourceUrl("https://github.com/fixture/project/issues/1"),
    ).toBeTruthy();
    expect(
      parseEvent({
        seq: -1,
        stage: "POLICY",
        status: "running",
        at: "now",
        detail: "test",
      }),
    ).toBeUndefined();
    expect(
      parseEvent({
        seq: 1,
        stage: "POLICY",
        status: "running",
        at: "now",
        detail: "test",
      })?.seq,
    ).toBe(1);
  });
  it("sorts unknown difficulty last in either direction without changing gates", () => {
    const rows = [
      { issue_id: 1, difficulty: null, gate: "BLOCKED" },
      { issue_id: 2, difficulty: 2, gate: "NEEDS_REVIEW" },
      { issue_id: 3, difficulty: 5, gate: "NEEDS_APPROVAL" },
    ] as Assessment[];
    expect(
      sortAssessments(rows, "difficulty", false).map((r) => r.issue_id),
    ).toEqual([2, 3, 1]);
    expect(
      sortAssessments(rows, "difficulty", true).map((r) => r.issue_id),
    ).toEqual([3, 2, 1]);
    expect(rows[0].gate).toBe("BLOCKED");
  });
  it.each([
    new ApiError("backend_offline", 503),
    new ApiError("quota_exhausted", 429),
    new ApiError("secret-response-body", 422),
    new ApiError("arbitrary-body", 403),
  ])("provides useful safe errors", (error) => {
    expect(errorMessage(error)).not.toContain("response-body");
    expect(errorMessage(error)).not.toContain("arbitrary-body");
    expect(errorMessage(error).length).toBeGreaterThan(25);
  });
});

it("normalizes reusable profile aliases without inventing proficiency", () => {
  expect(normalizedTags("py, Python, ts, node, Pytest")).toEqual([
    "Python",
    "TypeScript",
    "Node.js",
    "Pytest",
  ]);
});
it("filters actual labels, skill evidence, gates and unknown difficulty independently", () => {
  const rows = [
    {
      issue_id: 1,
      repository: "synthetic/payments",
      title: "Fix parser",
      problem: "boundary",
      labels: ["bug"],
      skill_matches: [{ skill: "Python" }],
      gate: "NEEDS_REVIEW",
      repository_language: "Python",
      difficulty: null,
    },
    {
      issue_id: 2,
      repository: "synthetic/ui",
      title: "Focus test",
      problem: "keyboard",
      labels: ["accessibility"],
      skill_matches: [],
      gate: "BLOCKED",
      repository_language: "TypeScript",
      difficulty: 2,
    },
  ] as unknown as Assessment[];
  const filters = { query: "", gate: "", language: "", difficulty: "" };
  expect(
    filterAssessments(rows, { ...filters, query: "accessibility" }).map(
      (r) => r.issue_id,
    ),
  ).toEqual([2]);
  expect(
    filterAssessments(rows, {
      ...filters,
      query: "Python",
      difficulty: "unknown",
    }).map((r) => r.issue_id),
  ).toEqual([1]);
  expect(
    filterAssessments(rows, { ...filters, difficulty: "3" }).map(
      (r) => r.issue_id,
    ),
  ).toEqual([2]);
  expect(filterAssessments(rows, { ...filters, gate: "CANDIDATE" })).toEqual(
    [],
  );
  expect(rows[0].gate).toBe("NEEDS_REVIEW");
});
