"use client";
import { useEffect, useRef } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { api } from "@/lib/api";
import { useLiveRun } from "@/lib/use-live-run";
import { dateLabel } from "@/lib/types";
import { ProfileForm } from "./profile-form";
import { RunProgress } from "./run-progress";
import { ResultsTable } from "./results-table";
import { IssueInspector } from "./issue-inspector";
import { EmptyState, ErrorNotice, Loading } from "./ui";

export function Workspace() {
  const router = useRouter();
  const params = useSearchParams();
  const history = useQuery({ queryKey: ["runs"], queryFn: api.runs });
  const saved = useQuery({ queryKey: ["saved"], queryFn: api.saved });
  const runId = params.get("run") ?? history.data?.[0]?.id;
  const live = useLiveRun(runId);
  const report = live.report.data;
  const assessments =
    report?.assessments ?? live.run.data?.partial_assessments ?? [];
  const explicit = params.get("issue");
  const previousSelection = useRef<string | null>(null);
  useEffect(() => {
    const previous = previousSelection.current;
    previousSelection.current = explicit;
    if (!window.matchMedia("(max-width: 1279px)").matches) return;
    const frame = requestAnimationFrame(() => {
      if (explicit)
        (
          document.querySelector(".inspector-header h2") as HTMLElement | null
        )?.focus({ preventScroll: true });
      else if (previous)
        document
          .getElementById(`issue-${previous}`)
          ?.focus({ preventScroll: true });
    });
    return () => cancelAnimationFrame(frame);
  }, [explicit]);
  const selected =
    assessments.find((a) => a.issue_id === Number(explicit)) ?? assessments[0];
  const savedIds = new Set(saved.data?.map((row) => row.assessment.issue_id));
  function select(issue: number) {
    router.push(`/?run=${runId}&issue=${issue}`, { scroll: false });
  }
  return (
    <div className="workspace-page">
      <div className="page-heading">
        <div>
          <p className="eyebrow">INVESTIGATION WORKSPACE</p>
          <h1>Explore</h1>
          <p>
            Find a task that fits. Review contribution rules before starting.
          </p>
        </div>
        <span className="read-only-label">
          READ ONLY <span aria-hidden="true">↗</span>
        </span>
      </div>
      <ProfileForm />
      {history.error && (
        <ErrorNotice
          error={history.error}
          retry={() => void history.refetch()}
        />
      )}
      {(history.isPending && !runId) || (runId && live.run.isPending) ? (
        <Loading />
      ) : null}
      {live.run.error && (
        <ErrorNotice
          error={live.run.error}
          retry={() => void live.run.refetch()}
        />
      )}
      {live.run.data && (
        <RunProgress
          run={live.run.data}
          events={live.events}
          connection={live.connection}
          disconnect={live.disconnect}
          reconnect={live.reconnect}
        />
      )}
      {live.report.error && (
        <ErrorNotice
          error={live.report.error}
          retry={() => void live.report.refetch()}
        />
      )}
      {live.report.isFetching && !report && (
        <Loading label="Loading persisted report…" />
      )}
      {assessments.length > 0 ? (
        <>
          <div className="section-heading">
            <div>
              <h2>
                {report ? "Investigation results" : "Partial observations"}
              </h2>
              <span>
                {report
                  ? `Snapshot ${dateLabel(report.generated_at)}`
                  : "Checks are still in progress; decisions may change."}
              </span>
            </div>
            <span className="field-hint">
              {report?.evidence.length ?? "Partial"} evidence records
            </span>
          </div>
          <div className={`workspace-split ${explicit ? "has-selection" : ""}`}>
            <ResultsTable
              assessments={assessments}
              report={report}
              selected={selected?.issue_id}
              onSelect={select}
              savedIds={savedIds}
            />
            {selected && runId && (
              <IssueInspector
                key={`${runId}:${selected.issue_id}`}
                assessment={selected}
                report={report}
                runId={runId}
                saved={savedIds.has(selected.issue_id)}
                completed={live.run.data?.status === "completed"}
                close={() => router.push(`/?run=${runId}`, { scroll: false })}
              />
            )}
          </div>
          {report && (
            <details className="report-caveats">
              <summary>Search coverage & limitations</summary>
              <ul>
                {report.caveats.map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            </details>
          )}
        </>
      ) : (
        !history.isPending &&
        (!runId || !live.run.isPending) && (
          <EmptyState
            icon={Search}
            title={
              live.run.data?.status === "completed"
                ? "No matching issues in this search"
                : runId
                  ? "Evidence is still being gathered"
                  : "A good contribution starts with a clear brief"
            }
          >
            <p>
              {live.run.data?.status === "completed"
                ? "No candidates were invented. Broaden your scope or remove a restrictive filter to start a new investigation."
                : runId
                  ? "Partial results will appear after enrichment. Follow the durable stages above."
                  : "Choose your skills and scope above, then investigate public repositories. No model connection is required."}
            </p>
          </EmptyState>
        )
      )}
    </div>
  );
}
