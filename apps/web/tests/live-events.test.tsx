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
