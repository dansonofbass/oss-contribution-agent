import { act, renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { expect, it, vi } from "vitest";
import { useLiveRun } from "@/lib/use-live-run";

it("replays past pauses and resumes in order, closes only after checking current terminal state", async () => {
  const instances: FakeEvents[] = [];
  class FakeEvents {
    static CLOSED = 2;
    readyState = 1;
    onopen?: () => void;
    onerror?: () => void;
    listener?: (event: MessageEvent<string>) => void;
    close = vi.fn();
    constructor() {
      instances.push(this);
    }
    addEventListener(
      _name: string,
      callback: (event: MessageEvent<string>) => void,
    ) {
      this.listener = callback;
    }
    emit(seq: number, status: string) {
      this.listener?.(
        new MessageEvent("progress", {
          data: JSON.stringify({
            seq,
            stage: "CONTROL",
            status,
            at: "2026-12-29T00:00:00Z",
            detail: "Synthetic durable event",
          }),
        }),
      );
    }
  }
  vi.stubGlobal("EventSource", FakeEvents);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) =>
      Response.json(
        url.endsWith("/report")
          ? { assessments: [], evidence: [] }
          : { id: "run", status: "completed" },
      ),
    ),
  );
  const query = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const { result } = renderHook(() => useLiveRun("run"), {
    wrapper: ({ children }) => (
      <QueryClientProvider client={query}>{children}</QueryClientProvider>
    ),
  });
  await waitFor(() => expect(instances).toHaveLength(1));
  const source = instances[0];
  act(() => {
    source.emit(1, "paused");
    source.emit(2, "queued");
    source.emit(3, "completed");
    source.emit(3, "completed");
  });
  await waitFor(() =>
    expect(result.current.events.map((event) => event.seq)).toEqual([1, 2, 3]),
  );
  expect(source.close).not.toHaveBeenCalled();
  act(() => source.onerror?.());
  await waitFor(() => expect(source.close).toHaveBeenCalled());
  expect(result.current.connection).toBe("stopped");
});

it("hosted advance response supplies status without duplicate polling and stops at a terminal checkpoint", async () => {
  const calls: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      calls.push(url);
      if (url.endsWith("/runtime")) return Response.json({ mode: "hosted" });
      if (url.endsWith("/advance"))
        return Response.json({ id: "hosted-run", status: "completed" });
      if (url.endsWith("/event-log")) return Response.json([]);
      if (url.endsWith("/report"))
        return Response.json({ assessments: [], evidence: [] });
      return Response.json({ id: "hosted-run", status: "queued" });
    }),
  );
  const query = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const { result, unmount } = renderHook(() => useLiveRun("hosted-run"), {
    wrapper: ({ children }) => (
      <QueryClientProvider client={query}>{children}</QueryClientProvider>
    ),
  });
  await waitFor(() => expect(result.current.connection).toBe("stopped"));
  expect(calls.filter((u) => u.endsWith("/runs/hosted-run"))).toHaveLength(1);
  expect(calls.filter((u) => u.endsWith("/advance"))).toHaveLength(1);
  expect(result.current.run.data?.status).toBe("completed");
  unmount();
});
