"use client";
import { Fragment, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Bookmark, Check, AlertTriangle, ArrowUpRight } from "lucide-react";
import { api } from "@/lib/api";
import {
  dateLabel,
  gateLabels,
  safeSourceUrl,
  type Assessment,
  type Report,
} from "@/lib/types";
import {
  filterAssessments,
  sortAssessments,
  type SortKey,
  type ResultFilters,
} from "@/lib/results";
import { ErrorNotice, Gate } from "./ui";

export function ResultsTable({
  assessments,
  selected,
  onSelect,
  savedIds,
  runId,
  completed,
}: {
  assessments: Assessment[];
  report?: Report;
  selected?: number;
  onSelect: (id: number) => void;
  savedIds: Set<number>;
  runId?: string;
  completed?: boolean;
}) {
  const query = useQueryClient();
  const [sort, setSort] = useState("fit");
  const [filters, setFilters] = useState<ResultFilters>({
    query: "",
    gate: "",
    language: "",
    difficulty: "",
  });
  const bookmark = useMutation({
    mutationFn: (id: number) =>
      savedIds.has(id) ? api.unsaveIssue(id) : api.saveIssue(runId!, id),
    onSuccess: () => query.invalidateQueries({ queryKey: ["saved"] }),
  });
  const visible = sortAssessments(
    filterAssessments(assessments, filters),
    sort as SortKey,
    ["fit", "updated"].includes(sort),
  );
  const rows = [
    ...visible.filter((a) => a.gate !== "BLOCKED"),
    ...visible.filter((a) => a.gate === "BLOCKED"),
  ];
  const languages = [
    ...new Set(
      assessments
        .map((a) => a.repository_language)
        .filter((s): s is string => !!s),
    ),
  ].sort();
  function filter(key: keyof ResultFilters, value: string) {
    setFilters((f) => ({ ...f, [key]: value }));
  }
  return (
    <section className="results-pane" aria-label="Issue results">
      <div className="results-toolbar">
        <input
          type="search"
          aria-label="Search results"
          placeholder="Filter by title, repository or skill"
          value={filters.query}
          onChange={(e) => filter("query", e.target.value)}
        />
        <label>
          <span className="sr-only">Contribution status</span>
          <select
            aria-label="Contribution status"
            value={filters.gate}
            onChange={(e) => filter("gate", e.target.value)}
          >
            <option value="">All statuses</option>
            {Object.entries(gateLabels).map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span className="sr-only">Result language</span>
          <select
            aria-label="Result language"
            value={filters.language}
            onChange={(e) => filter("language", e.target.value)}
          >
            <option value="">All languages</option>
            {languages.map((l) => (
              <option key={l}>{l}</option>
            ))}
          </select>
        </label>
        <label>
          <span className="sr-only">Result difficulty</span>
          <select
            aria-label="Result difficulty"
            value={filters.difficulty}
            onChange={(e) => filter("difficulty", e.target.value)}
          >
            <option value="">Any difficulty</option>
            <option value="3">3/10 or less</option>
            <option value="5">5/10 or less</option>
            <option value="unknown">Unknown only</option>
          </select>
        </label>
        <label>
          <span className="sr-only">Sort results</span>
          <select
            aria-label="Sort results"
            value={sort}
            onChange={(e) => setSort(e.target.value)}
          >
            <option value="fit">Best evidenced fit</option>
            <option value="updated">Recently updated</option>
            <option value="difficulty">Lowest difficulty</option>
            <option value="title">Issue title</option>
            <option value="repository">Repository</option>
            <option value="gate">Contribution status</option>
          </select>
        </label>
      </div>
      {bookmark.error && <ErrorNotice error={bookmark.error} />}
      {rows.length ? (
        <ul className="issue-list">
          {rows.map((row, index) => (
            <Fragment key={row.issue_id}>
              {(index === 0 ||
                (row.gate === "BLOCKED" &&
                  rows[index - 1].gate !== "BLOCKED")) && (
                <li className="result-group">
                  {row.gate === "BLOCKED"
                    ? "Blocked - excluded from the shortlist"
                    : "For your review"}
                  <span className="results-count">
                    {index === 0
                      ? `${rows.length} of ${assessments.length} shown`
                      : "Confirmed blockers"}
                  </span>
                </li>
              )}
              <li
                className={
                  selected === row.issue_id
                    ? "issue-row selected-row"
                    : "issue-row"
                }
              >
                <button
                  className="icon-button"
                  disabled={!completed || !runId || bookmark.isPending}
                  aria-label={`${savedIds.has(row.issue_id) ? "Unsave" : "Save"} issue #${row.number} in ${row.repository}`}
                  aria-pressed={savedIds.has(row.issue_id)}
                  title={
                    completed
                      ? "Save this issue"
                      : "Saving is available after the report completes"
                  }
                  onClick={() => bookmark.mutate(row.issue_id)}
                >
                  {savedIds.has(row.issue_id) ? (
                    <Check size={16} />
                  ) : (
                    <Bookmark size={16} />
                  )}
                </button>
                <div>
                  <div className="repo-name">
                    {row.repository}
                    <span>#{row.number}</span>
                  </div>
                  <button
                    id={`issue-${row.issue_id}`}
                    className="issue-title"
                    aria-pressed={selected === row.issue_id}
                    onClick={() => onSelect(row.issue_id)}
                  >
                    {row.title}
                  </button>
                  {row.problem && (
                    <p className="issue-description">{row.problem}</p>
                  )}
                  <p className="issue-why">
                    {row.skill_matches.length
                      ? `Matches ${row.skill_matches.map((m) => m.skill).join(", ")}`
                      : "Skill match not established from task evidence"}
                  </p>
                  {row.blockers.length > 0 || row.approvals.length > 0 ? (
                    <p className="issue-warning">
                      <AlertTriangle size={12} />
                      {row.blockers[0] ?? row.approvals[0]}
                    </p>
                  ) : null}
                  <div className="issue-bottom">
                    <span>{row.repository_language ?? "Language unknown"}</span>
                    {(row.labels ?? []).slice(0, 3).map((label) => (
                      <span className="issue-label" key={label}>
                        {label}
                      </span>
                    ))}
                    <span>Updated {dateLabel(row.updated_at)}</span>
                    <a
                      href={safeSourceUrl(row.url)}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      Open on GitHub{" "}
                      <ArrowUpRight size={11} style={{ display: "inline" }} />
                    </a>
                  </div>
                </div>
                <div className="issue-row-meta">
                  <Gate gate={row.gate} />
                  <div>
                    <span className="fit-number">
                      {row.fit_score == null
                        ? "Fit unknown"
                        : `Fit ${Math.round(row.fit_score)}/100`}
                    </span>
                    {row.fit_score !== null && (
                      <small>
                        provisional / {Math.round(row.fit_coverage * 100)}%
                        coverage
                      </small>
                    )}
                  </div>
                  <div>
                    {row.difficulty == null
                      ? "Difficulty unknown"
                      : `${row.difficulty}/10 difficulty`}
                    <small>
                      {row.difficulty_confidence ?? "unknown"} confidence
                    </small>
                  </div>
                </div>
              </li>
            </Fragment>
          ))}
        </ul>
      ) : (
        <div className="results-empty" role="status">
          No issues match these result filters.{" "}
          <button
            className="text-button"
            onClick={() =>
              setFilters({ query: "", gate: "", language: "", difficulty: "" })
            }
          >
            Clear result filters
          </button>
        </div>
      )}
      <p className="results-summary">
        Fit measures observed evidence, not acceptance. Promising never
        guarantees availability. Unknown values remain unknown.
      </p>
    </section>
  );
}
