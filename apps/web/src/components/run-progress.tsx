"use client";
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pause, Play, Square, Radio, Unplug } from "lucide-react";
import { api } from "@/lib/api";
import { dateLabel, type ProgressEvent, type RunView } from "@/lib/types";
import { ErrorNotice } from "./ui";

const groups = [
  { label: "Searching repositories", start: 0, end: 3 },
  { label: "Finding issues", start: 3, end: 6 },
  { label: "Checking policies", start: 6, end: 7 },
  { label: "Checking conflicts", start: 7, end: 9 },
  { label: "Analyzing skill fit", start: 9, end: 10 },
  { label: "Estimating difficulty", start: 9, end: 10 },
  { label: "Preparing results", start: 10, end: 13 },
];
const stageNames: Record<string, string> = {
  VALIDATE: "Validating your search",
  QUERY_PLAN: "Preparing search queries",
  REPO_DISCOVERY: "Searching repositories",
  ISSUE_DISCOVERY: "Finding issues",
  FILTER_DEDUP: "Screening duplicate and unsuitable issues",
  ENRICH: "Reading issue and repository details",
  POLICY: "Checking contribution policies",
  CONFLICT: "Checking claims and competing pull requests",
  COMMUNITY: "Reviewing community activity",
  RANK: "Analyzing skill fit and estimating difficulty",
  OPTIONAL_LLM: "Optional interpretation of public evidence",
  REPORT: "Preparing results",
  AWAIT_SELECTION: "Saving your report",
};

export function RunProgress({
  run,
  events,
  connection,
  disconnect,
  reconnect,
}: {
  run: RunView;
  events: ProgressEvent[];
  connection: string;
  disconnect: () => void;
  reconnect: () => void;
}) {
  const query = useQueryClient();
  const runtime = useQuery({
    queryKey: ["runtime"],
    queryFn: api.runtime,
    retry: false,
  });
  const cap = runtime.data?.mode === "hosted" ? 180 : 500;
  const [budget, setBudget] = useState(() =>
    Math.max(160, run.requests_used + 20),
  );
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!run.retry_at) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [run.retry_at]);
  const active = ["queued", "running"].includes(run.status);
  const resumable = ["paused", "cancelled", "failed"].includes(run.status);
  const atCap = !!run.error?.includes("budget") && run.requests_used >= cap;
  const waiting = !!run.retry_at && run.retry_at * 1000 > now;
  const actualBudget = Math.min(budget, cap);
  const control = useMutation({
    mutationFn: ({
      action,
      more,
    }: {
      action: "pause" | "resume" | "cancel";
      more?: number;
    }) => api.control(run.id, action, more),
    onSuccess: (data) => {
      query.setQueryData(["run", run.id], data);
      void query.invalidateQueries({ queryKey: ["runs"] });
      reconnect();
    },
  });
  return (
    <section className="run-progress" aria-label="Investigation progress">
      <div className="run-status-line">
        <div>
          <span className={`run-state state-${run.status}`}>
            <span className="status-dot" />
            {run.status}
          </span>
          <span className="field-hint">{run.requests_used} GitHub reads</span>
          <span className="mono run-id">{run.id.slice(0, 8)}</span>
        </div>
        <div className="run-controls">
          {active && (
            <>
              <button
                className="button small"
                disabled={control.isPending}
                onClick={() => control.mutate({ action: "pause" })}
              >
                <Pause size={13} />
                Pause
              </button>
              <button
                className="button small"
                disabled={control.isPending}
                onClick={() => control.mutate({ action: "cancel" })}
              >
                <Square size={13} />
                Cancel
              </button>
            </>
          )}
          {resumable && (
            <button
              className="button small"
              disabled={
                control.isPending ||
                waiting ||
                atCap ||
                (!!run.error?.includes("budget") &&
                  actualBudget <= run.requests_used)
              }
              onClick={() =>
                control.mutate({
                  action: "resume",
                  more: run.error?.includes("budget")
                    ? actualBudget
                    : undefined,
                })
              }
            >
              <Play size={13} />
              Resume
            </button>
          )}
        </div>
      </div>
      <ol className="stage-track" aria-label="Search stages">
        {groups.map(({ label, start, end }) => (
          <li
            key={label}
            className={
              run.stage_index >= end
                ? "done"
                : run.stage_index >= start && active
                  ? "current"
                  : ""
            }
          >
            <span aria-hidden="true" />
            {label}
          </li>
        ))}
      </ol>
      <div className="progress-caption" role="status">
        <span>
          {run.status === "completed"
            ? "Report saved. Review evidence before starting work."
            : (stageNames[run.next_stage ?? ""] ?? "Waiting for the next step")}
        </span>
        <span>
          {runtime.data?.mode === "hosted" && active
            ? "Progresses while this page is open"
            : active
              ? "Live progress"
              : "Saved checkpoint"}
        </span>
      </div>
      {run.error && (
        <div className="notice warning">
          <div>
            <p>
              {run.error.includes("quota")
                ? "Rate limit reached. Your progress has been saved."
                : run.error.includes("budget")
                  ? "This search reached its read budget."
                  : "Search paused or interrupted. Your progress has been saved."}
            </p>
            <p>
              {run.retry_at
                ? `Retry after ${dateLabel(new Date(run.retry_at * 1000).toISOString())}.`
                : atCap
                  ? "Start a narrower search; this run has reached the server limit."
                  : "Resume continues from the last checkpoint."}
            </p>
          </div>
          {run.error.includes("budget") && !atCap && (
            <label className="budget-input">
              New total read budget
              <input
                aria-label="New total read budget"
                type="number"
                min={run.requests_used + 1}
                max={cap}
                value={actualBudget}
                onChange={(e) => setBudget(Number(e.target.value))}
              />
            </label>
          )}
        </div>
      )}
      {control.error && <ErrorNotice error={control.error} />}
      <details className="event-log">
        <summary>Technical details and {events.length} recorded events</summary>
        <div className="run-controls">
          <span className="field-hint">{connection}</span>
          <button
            className="button small"
            aria-label={
              connection === "disconnected"
                ? "Reconnect live feed"
                : "Disconnect live feed"
            }
            onClick={connection === "disconnected" ? reconnect : disconnect}
          >
            {connection === "disconnected" ? (
              <Radio size={13} />
            ) : (
              <Unplug size={13} />
            )}{" "}
            {connection === "disconnected" ? "Reconnect" : "Disconnect"}
          </button>
        </div>
        <ol>
          {events.map((event) => (
            <li key={event.seq}>
              <span className="mono">{event.seq}</span>
              <span>
                {stageNames[event.stage] ?? event.stage.replaceAll("_", " ")}
                <small>{event.detail}</small>
              </span>
              <time dateTime={event.at}>{dateLabel(event.at)}</time>
            </li>
          ))}
        </ol>
      </details>
    </section>
  );
}
