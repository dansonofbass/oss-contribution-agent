"use client";
import { useEffect, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Pause, Play, Radio, Square, Unplug } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { dateLabel, type ProgressEvent, type RunView } from "@/lib/types";
import { ErrorNotice } from "./ui";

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
  const [budget, setBudget] = useState(200);
  const active = run.status === "running" || run.status === "queued";
  const resumable = ["paused", "cancelled", "failed"].includes(run.status);
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!run.retry_at) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [run.retry_at]);
  const retryFuture = !!run.retry_at && run.retry_at * 1000 > now;
  const mutation = useMutation({
    mutationFn: ({
      action,
      more,
    }: {
      action: "pause" | "cancel" | "resume";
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
          <span className="mono run-id">{run.id.slice(0, 8)}</span>
          <span className="field-hint">{run.requests_used} reads used</span>
        </div>
        <div className="run-controls">
          {active && (
            <>
              <button
                className="button small"
                disabled={mutation.isPending}
                onClick={() => mutation.mutate({ action: "pause" })}
              >
                <Pause size={13} />
                Pause
              </button>
              <button
                className="button small"
                disabled={mutation.isPending}
                onClick={() => mutation.mutate({ action: "cancel" })}
              >
                <Square size={12} />
                Cancel
              </button>
            </>
          )}
          {resumable && (
            <button
              className="button small"
              disabled={mutation.isPending || retryFuture}
              onClick={() =>
                mutation.mutate({
                  action: "resume",
                  more: run.error?.includes("budget") ? budget : undefined,
                })
              }
            >
              <Play size={13} />
              Resume
            </button>
          )}
          <button
            className="icon-button"
            aria-label={
              connection === "disconnected"
                ? "Reconnect live feed"
                : "Disconnect live feed"
            }
            onClick={connection === "disconnected" ? reconnect : disconnect}
          >
            {connection === "disconnected" ? (
              <Radio size={15} />
            ) : (
              <Unplug size={15} />
            )}
          </button>
        </div>
      </div>
      {run.error && (
        <div className="notice compact" role="status">
          <span>
            {run.error.includes("quota")
              ? "Quota pause."
              : run.error.includes("budget")
                ? "Read budget reached."
                : "Investigation interrupted."}{" "}
            {run.retry_at
              ? `Retry after ${dateLabel(new Date(run.retry_at * 1000).toISOString())}.`
              : "Resume uses the last durable checkpoint."}
          </span>
          {run.error.includes("budget") && (
            <label className="budget-input">
              New total budget
              <input
                aria-label="New total read budget"
                type="number"
                min={run.requests_used + 1}
                max={500}
                value={budget}
                onChange={(event) => setBudget(Number(event.target.value))}
              />
            </label>
          )}
        </div>
      )}
      <ol className="stage-track" aria-label="Durable workflow stages">
        {[
          ["Search", 4],
          ["Enrich", 6],
          ["Policy", 7],
          ["Conflicts", 8],
          ["Community", 9],
          ["Rank", 10],
          ["Report", 13],
        ].map(([label, boundary], index) => (
          <li
            key={label}
            className={
              run.stage_index >= Number(boundary)
                ? "done"
                : run.stage_index >= [0, 4, 6, 7, 8, 9, 10][index]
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
            ? "Report persisted · awaiting your review"
            : `${run.next_stage?.replaceAll("_", " ") ?? "Awaiting checkpoint"} · no estimated percentage`}
        </span>
        <span>
          {connection === "connected" && active
            ? "Live events connected"
            : connection === "reconnecting"
              ? "Reconnecting · status polling active"
              : connection === "disconnected"
                ? "Live feed disconnected · status polling active"
                : "Durable event log"}
        </span>
      </div>
      <details className="event-log">
        <summary>View {events.length} progress events</summary>
        <ol>
          {events.map((event) => (
            <li key={event.seq}>
              <span className="mono">{String(event.seq).padStart(2, "0")}</span>
              <span>
                {event.stage.replaceAll("_", " ")}
                <small>{event.detail}</small>
              </span>
              <time dateTime={event.at}>{dateLabel(event.at)}</time>
            </li>
          ))}
        </ol>
      </details>
      {mutation.error && (
        <ErrorNotice
          error={
            mutation.error instanceof ApiError
              ? mutation.error
              : new ApiError("request_failed", 503)
          }
        />
      )}
    </section>
  );
}
