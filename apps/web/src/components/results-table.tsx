"use client";
import { useState } from "react";
import { ArrowDown, ArrowUp, Bookmark } from "lucide-react";
import {
  dateLabel,
  numeric,
  record,
  text,
  safeSourceUrl,
  type Assessment,
  type Report,
} from "@/lib/types";
import { sortAssessments, type SortKey } from "@/lib/results";
import { Gate } from "./ui";

export function ResultsTable({
  assessments,
  report,
  selected,
  onSelect,
  savedIds,
}: {
  assessments: Assessment[];
  report?: Report;
  selected?: number;
  onSelect: (id: number) => void;
  savedIds: Set<number>;
}) {
  const [sort, setSort] = useState<SortKey>("gate");
  const [descending, setDescending] = useState(false);
  const [view, setView] = useState<"issues" | "repositories">("issues");
  const ordered = sortAssessments(assessments, sort, descending);
  const sorted = [
    ...ordered.filter((a) => a.gate !== "BLOCKED"),
    ...ordered.filter((a) => a.gate === "BLOCKED"),
  ];
  function column(label: string, key: SortKey, className = "") {
    const active = sort === key;
    return (
      <th
        scope="col"
        className={className}
        aria-sort={active ? (descending ? "descending" : "ascending") : "none"}
      >
        <button
          onClick={() => {
            setSort(key);
            setDescending(active && !descending);
          }}
        >
          {label}
          {active &&
            (descending ? <ArrowDown size={12} /> : <ArrowUp size={12} />)}
        </button>
      </th>
    );
  }
  const names = [...new Set(sorted.map((row) => row.repository))];
  return (
    <div className="results-pane">
      <div className="results-toolbar">
        <div className="view-switch" aria-label="Result view">
          <button
            className={view === "issues" ? "selected" : ""}
            aria-pressed={view === "issues"}
            onClick={() => setView("issues")}
          >
            Issues <span>{assessments.length}</span>
          </button>
          <button
            className={view === "repositories" ? "selected" : ""}
            aria-pressed={view === "repositories"}
            onClick={() => setView("repositories")}
          >
            Repositories <span>{names.length}</span>
          </button>
        </div>
        <span className="field-hint">Bounded results</span>
      </div>
      {assessments.every((a) => a.gate === "BLOCKED") ? (
        <p className="notice">
          No shortlist passed the checked gates. Blocked observations are shown
          separately below; try a different scope or profile.
        </p>
      ) : null}
      {view === "issues" ? (
        <div className="table-scroll">
          <table className="results-table">
            <caption className="sr-only">
              Investigated issues. Select a title to inspect evidence. Sorting
              changes display order only.
            </caption>
            <thead>
              <tr>
                {column("Issue", "title")}
                {column("Gate", "gate")}
                {column("Fit", "fit", "numeric-cell")}
                {column("Effort", "difficulty", "numeric-cell")}
                {column("Updated", "updated", "updated-column")}
              </tr>
            </thead>
            <tbody>
              {sorted.map((row) => (
                <tr
                  key={row.issue_id}
                  className={selected === row.issue_id ? "selected-row" : ""}
                >
                  <td>
                    <span className="repo-name">
                      {row.repository}{" "}
                      <span className="mono">#{row.number}</span>
                      {savedIds.has(row.issue_id) && (
                        <Bookmark size={12} aria-label="Saved" />
                      )}
                    </span>
                    <button
                      className="issue-title"
                      id={`issue-${row.issue_id}`}
                      onClick={() => onSelect(row.issue_id)}
                      aria-pressed={selected === row.issue_id}
                    >
                      {row.title}
                    </button>
                    <span className="issue-summary">
                      {row.problem?.slice(0, 180) ||
                        "Review issue evidence for task scope."}
                    </span>
                    <span className="issue-summary">
                      {row.skill_matches.length
                        ? `Matches: ${row.skill_matches.map((m) => m.skill).join(", ")}`
                        : "Task skill evidence incomplete"}{" "}
                      Checked {dateLabel(row.checked_at)}
                    </span>
                    <span className="issue-actions">
                      <a
                        href={safeSourceUrl(row.url)}
                        target="_blank"
                        rel="noreferrer"
                      >
                        Open issue on GitHub
                      </a>
                      <a
                        href={safeSourceUrl(
                          `https://github.com/${row.repository}`,
                        )}
                        target="_blank"
                        rel="noreferrer"
                      >
                        Open repository
                      </a>
                    </span>
                    <span className="issue-language">
                      {row.repository_language ??
                        text(
                          report?.repositories.find(
                            (repo) => record(repo).full_name === row.repository,
                          )?.language,
                        )}{" "}
                      <span aria-hidden="true">·</span> repository language
                    </span>
                  </td>
                  <td>
                    {row.gate === "BLOCKED" ? (
                      <span className="field-hint">Excluded</span>
                    ) : null}
                    <Gate gate={row.gate} />
                  </td>
                  <td className="numeric-cell mono">
                    {row.fit_score == null
                      ? "Unknown"
                      : Math.round(row.fit_score)}
                    <small>
                      {row.fit_score == null
                        ? "unknown"
                        : `provisional - ${Math.round(row.fit_coverage * 100)}% coverage`}
                    </small>
                  </td>
                  <td className="numeric-cell mono">
                    {row.difficulty ?? "—"}
                    <small>
                      {row.difficulty === null
                        ? "unknown"
                        : `/10 - ${row.difficulty_confidence ?? "low"}`}
                    </small>
                  </td>
                  <td className="updated-column table-date">
                    {dateLabel(row.updated_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="table-scroll">
          <table className="results-table">
            <caption className="sr-only">
              Examined repositories, sorted by repository name
            </caption>
            <thead>
              <tr>
                {column("Repository", "repository")}
                <th scope="col">Language</th>
                <th scope="col">Stars</th>
                <th scope="col">Issues</th>
              </tr>
            </thead>
            <tbody>
              {[...names]
                .sort((a, b) =>
                  descending && sort === "repository"
                    ? b.localeCompare(a)
                    : a.localeCompare(b),
                )
                .map((name) => {
                  const repository = record(
                    report?.repositories.find(
                      (repo) => record(repo).full_name === name,
                    ),
                  );
                  const issue = assessments.find((a) => a.repository === name)!;
                  return (
                    <tr key={name}>
                      <td>
                        <button
                          className="issue-title"
                          id={`issue-${issue.issue_id}`}
                          onClick={() => onSelect(issue.issue_id)}
                        >
                          {name}
                        </button>
                        <span className="issue-summary">
                          {issue.problem?.slice(0, 180) ||
                            "Review issue evidence for task scope."}
                        </span>
                        <span className="issue-summary">
                          {issue.skill_matches.length
                            ? `Matches: ${issue.skill_matches.map((m) => m.skill).join(", ")}`
                            : "Task skill evidence incomplete"}{" "}
                          Checked {dateLabel(issue.checked_at)}
                        </span>
                        <span className="issue-actions">
                          <a
                            href={safeSourceUrl(issue.url)}
                            target="_blank"
                            rel="noreferrer"
                          >
                            Open issue on GitHub
                          </a>
                          <a
                            href={safeSourceUrl(
                              `https://github.com/${issue.repository}`,
                            )}
                            target="_blank"
                            rel="noreferrer"
                          >
                            Open repository
                          </a>
                        </span>
                        <span className="issue-language">
                          {text(record(repository.license).spdx_id)} license
                        </span>
                      </td>
                      <td>{text(repository.language)}</td>
                      <td className="mono">
                        {numeric(
                          repository.stargazers_count,
                        )?.toLocaleString() ?? "Unknown"}
                      </td>
                      <td>
                        {
                          assessments.filter((a) => a.repository === name)
                            .length
                        }{" "}
                        examined
                      </td>
                    </tr>
                  );
                })}
            </tbody>
          </table>
        </div>
      )}
      <p className="table-footnote">
        Fit is a heuristic, effort is an estimate. Neither establishes
        permission or availability.
      </p>
    </div>
  );
}
