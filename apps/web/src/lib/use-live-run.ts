"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, request } from "./api";
import { parseEvent, terminalStatuses, type ProgressEvent } from "./types";

export function useLiveRun(runId: string | undefined) {
  const query = useQueryClient();
  const [enabled, setEnabled] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const [connection, setConnection] = useState("connecting");
  const cursors = useRef(new Map<string, number>());
  const runtime = useQuery({
    queryKey: ["runtime"],
    queryFn: () => request<{ mode: string }>("runtime"),
    retry: false,
  });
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
    if (runtime.isPending) return;
    if (runtime.data?.mode === "hosted") {
      let disposed = false;
      let timer: ReturnType<typeof setTimeout>;
      const controller = new AbortController();
      async function poll() {
        try {
          const current = await api.run(runId!);
          if (disposed) return;
          query.setQueryData(["run", runId], current);
          const log = await request<ProgressEvent[]>(
            `runs/${runId}/event-log`,
            { signal: controller.signal },
          );
          if (disposed) return;
          query.setQueryData(["events", runId], log);
          if (terminalStatuses.has(current.status)) {
            setConnection("stopped");
            void query.invalidateQueries({ queryKey: ["runs"] });
            return;
          }
          setConnection("polling · advances while this page is open");
          await request(`runs/${runId}/advance`, {
            method: "POST",
            headers: { "Idempotency-Key": crypto.randomUUID() },
            signal: controller.signal,
          });
        } catch {
          if (!disposed) setConnection("reconnecting · polling");
        }
        if (!disposed) timer = setTimeout(() => void poll(), 3500);
      }
      void poll();
      return () => {
        disposed = true;
        clearTimeout(timer);
        controller.abort();
      };
    }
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
  }, [runId, enabled, attempt, query, runtime.data?.mode, runtime.isPending]);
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
