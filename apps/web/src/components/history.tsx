"use client";
import Link from "next/link";
import { useState } from "react";
import { useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, History as HistoryIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { dateLabel } from "@/lib/types";
import { EmptyState, ErrorNotice, Loading } from "./ui";

export function HistoryView() {
  const query = useQueryClient();
  const router = useRouter();
  const runs = useQuery({
    queryKey: ["runs"],
    queryFn: api.runs,
    refetchInterval: (query) =>
      query.state.data?.some((run) =>
        ["queued", "running"].includes(run.status),
      )
        ? 3000
        : false,
  });
  const profiles = useQuery({ queryKey: ["profiles"], queryFn: api.profiles });
  const [selected, setSelected] = useState<string[]>([]);
  const comparisons = useQueries({
    queries: selected.map((id) => ({
      queryKey: ["report", id],
      queryFn: () => api.report(id),
      staleTime: Infinity,
    })),
  });
  return (
    <div className="page-content">
      <div className="page-heading">
        <div>
          <p className="eyebrow">LOCAL INVESTIGATION RECORD</p>
          <h1>History</h1>
          <p>
            Reopen a persisted report or compare two completed investigations.
          </p>
        </div>
      </div>
      {runs.isPending && <Loading label="Loading investigation history…" />}
      {runs.error && (
        <ErrorNotice error={runs.error} retry={() => void runs.refetch()} />
      )}
      {runs.data?.length === 0 && (
        <EmptyState
          icon={HistoryIcon}
          title="Your first investigation belongs here"
        >
          <p>
            Completed and interrupted runs are saved in your workspace,
            including their checkpoints.
          </p>
          <Link className="button primary" href="/">
            Start an investigation
            <ArrowRight size={15} />
          </Link>
        </EmptyState>
      )}
      {!!runs.data?.length && (
        <div className="history-list">
          <div className="list-caption">
            <span>{runs.data.length} persisted investigations</span>
            <span>Select up to two completed reports to compare</span>
          </div>
          {runs.data.map((run) => (
            <article className="history-row" key={run.id}>
              <label className="compare-check">
                <input
                  type="checkbox"
                  aria-label={`Compare investigation ${run.id.slice(0, 8)}`}
                  checked={selected.includes(run.id)}
                  disabled={
                    run.status !== "completed" ||
                    (!selected.includes(run.id) && selected.length >= 2)
                  }
                  onChange={(event) =>
                    setSelected((current) =>
                      event.target.checked
                        ? [...current, run.id]
                        : current.filter((id) => id !== run.id),
                    )
                  }
                />
              </label>
              <div>
                <Link className="history-title" href={`/?run=${run.id}`}>
                  {run.profile.request}
                  <ArrowRight size={15} />
                </Link>
                <p>
                  {run.profile.repositories.join(", ") ||
                    run.profile.languages.join(", ") ||
                    "Public repositories"}{" "}
                  <span aria-hidden="true">·</span> target ≤{" "}
                  {run.profile.max_difficulty}/10
                </p>
                <span className="mono field-hint">{run.id.slice(0, 8)}</span>
              </div>
              <div className="history-meta">
                <span className={`run-state state-${run.status}`}>
                  {run.status}
                </span>
                <time dateTime={run.updated}>{dateLabel(run.updated)}</time>
              </div>
            </article>
          ))}
        </div>
      )}
      {selected.length > 0 && (
        <section className="comparison-section">
          <h2>Report comparison</h2>
          {selected.length < 2 && (
            <p>Select a second completed report to compare observed results.</p>
          )}
          <div className="table-scroll">
            <table className="comparison-table">
              <caption className="sr-only">
                Actual counts in selected persisted reports
              </caption>
              <thead>
                <tr>
                  <th scope="col">Observation</th>
                  {selected.map((id) => (
                    <th key={id} scope="col" className="mono">
                      {id.slice(0, 8)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {[
                  "Issues examined",
                  "Blocked",
                  "Needs approval",
                  "Needs review",
                  "Evidence records",
                ].map((label, i) => (
                  <tr key={label}>
                    <th scope="row">{label}</th>
                    {comparisons.map((comparison, j) => {
                      const report = comparison.data;
                      const values = report
                        ? [
                            report.assessments.length,
                            report.assessments.filter(
                              (a) => a.gate === "BLOCKED",
                            ).length,
                            report.assessments.filter(
                              (a) => a.gate === "NEEDS_APPROVAL",
                            ).length,
                            report.assessments.filter(
                              (a) => a.gate === "NEEDS_REVIEW",
                            ).length,
                            report.evidence.length,
                          ]
                        : [];
                      return (
                        <td key={selected[j]}>
                          {report
                            ? values[i]
                            : comparison.isPending
                              ? "Loading…"
                              : "Unavailable"}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="field-hint">
            Counts describe different bounded snapshots, not a repository health
            trend.
          </p>
        </section>
      )}
      <section className="saved-profiles-section">
        <div className="section-heading">
          <h2>Saved profiles</h2>
          <Link className="text-button" href="/profile">
            Manage your brief
            <ArrowRight size={14} />
          </Link>
        </div>
        {profiles.error && <ErrorNotice error={profiles.error} />}
        <p className="field-hint">
          {profiles.data?.length
            ? `${profiles.data.length} saved profile${profiles.data.length === 1 ? "" : "s"}. Load a saved profile from the advanced filters on Explore or Profile.`
            : "Save a profile from the advanced filters to reuse your search scope."}
        </p>
        {profiles.data?.map((profile) => (
          <div className="saved-profile-row" key={profile.id}>
            <strong>{profile.profile.request}</strong>
            <span>
              {profile.profile.skills.join(", ") || "No skills specified"}
            </span>
            <button
              className="button small"
              onClick={() => {
                query.setQueryData(["active-profile"], profile.profile);
                router.push("/");
              }}
            >
              Use profile
            </button>
            <span className="mono">≤ {profile.profile.max_difficulty}/10</span>
          </div>
        ))}
      </section>
    </div>
  );
}
