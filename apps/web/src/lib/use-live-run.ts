"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./api";
import { parseEvent, terminalStatuses, type ProgressEvent } from "./types";

export function useLiveRun(runId: string | undefined) {
  const query = useQueryClient();
  const [enabled, setEnabled] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const [connection, setConnection] = useState("connecting");
  const cursors = useRef(new Map<string, number>());
  const run = useQuery({
    queryKey: ["run", runId],
    queryFn: () => api.run(runId!),
    enabled: !!runId,
    refetchInterval: (data) =>
      data.state.data && !terminalStatuses.has(data.state.data.status)
        ? 3000
        : false,
  });
  const events = useQuery<ProgressEvent[]>({
    queryKey: ["events", runId],
    queryFn: async () => [],
    enabled: false,
    initialData: [],
  });
  const report = useQuery({
    queryKey: ["report", runId],
    queryFn: () => api.report(runId!),
    enabled: !!runId && run.data?.status === "completed",
    staleTime: Infinity,
  });
  useEffect(() => {
    if (!runId || !enabled) return;
    let disposed = false;
    const cachedEvents =
      query.getQueryData<ProgressEvent[]>(["events", runId]) ?? [];
    const last = cachedEvents.reduce(
      (seq, event) => Math.max(seq, event.seq),
      cursors.current.get(runId) ?? 0,
    );
    cursors.current.set(runId, last);
    const source = new EventSource(
      `/api/backend/runs/${runId}/events?after=${last}`,
    );
    source.onopen = () => setConnection("connected");
    source.addEventListener("progress", (message) => {
      let event: ProgressEvent | undefined;
      try {
        event = parseEvent(JSON.parse((message as MessageEvent<string>).data));
      } catch {
        return;
      }
      if (!event) return;
      const value = event;
      if (value.seq <= (cursors.current.get(runId) ?? 0)) return;
      cursors.current.set(runId, value.seq);
      query.setQueryData<ProgressEvent[]>(["events", runId], (current) =>
        [...(current ?? []).filter((e) => e.seq !== value.seq), value].sort(
          (a, b) => a.seq - b.seq,
        ),
      );
      void query.invalidateQueries({ queryKey: ["run", runId] });
      if (terminalStatuses.has(value.status)) {
        void query.invalidateQueries({ queryKey: ["runs"] });
      }
    });
    source.onerror = () => {
      if (disposed) return;
      setConnection("reconnecting");
      // A replay may contain historical pauses. Only current server state ends the feed.
      void query
        .fetchQuery({ queryKey: ["run", runId], queryFn: () => api.run(runId) })
        .then((current) => {
          if (!disposed && terminalStatuses.has(current.status)) {
            source.close();
            setConnection("stopped");
          }
        })
        .catch(() => {
          /* Polling and EventSource's bounded reconnect delay remain active. */
        });
    };
    return () => {
      disposed = true;
      source.close();
    };
  }, [runId, enabled, attempt, query]);
  const reconnect = useCallback(() => {
    setEnabled(true);
    setAttempt((value) => value + 1);
  }, []);
  return {
    run,
    report,
    events: events.data,
    connection: !enabled ? "disconnected" : connection,
    disconnect: () => setEnabled(false),
    reconnect,
  };
}
