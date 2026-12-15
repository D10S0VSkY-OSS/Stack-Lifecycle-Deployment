// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, expect, it, vi } from "vitest";
import type { ChatSession } from "../ui/dock-context";
import { useAssistantAgent, type OnSettled } from "./use-assistant-agent";

const queries = new QueryClient();
const refresh = vi.spyOn(queries, "invalidateQueries");
const wrapper = ({ children }: { children: ReactNode }) => (
  <QueryClientProvider client={queries}>{children}</QueryClientProvider>
);
const hook = (session: ChatSession, onSettled?: OnSettled) =>
  renderHook(() => useAssistantAgent(session, onSettled), { wrapper });

afterEach(() => vi.unstubAllGlobals());

const fresh = { id: "thread-1", messages: [] };

// A stream that never answers until it is aborted, like a run cut short by a remount.
function hangingFetch() {
  return vi.fn(
    (_url: string, init: RequestInit) =>
      new Promise<Response>((_resolve, reject) => {
        init.signal?.addEventListener("abort", () =>
          reject(new DOMException("aborted", "AbortError")),
        );
      }),
  );
}

it("does not show the failure of a run whose agent was discarded", async () => {
  vi.stubGlobal("fetch", hangingFetch());
  const { result, rerender } = renderHook(({ session }) => useAssistantAgent(session), {
    initialProps: { session: fresh as ChatSession },
    wrapper,
  });
  act(() => void result.current.send("hello"));
  expect(result.current.running).toBe(true);
  await act(async () => rerender({ session: { id: "thread-b", messages: [] } }));
  await act(() => new Promise((r) => setTimeout(r, 20)));
  expect(result.current.failed).toBeNull();
  expect(result.current.running).toBe(false);
});

it("refetches the page queries when a run ends, to show what the assistant wrote", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => Promise.reject(new Error("offline"))),
  );
  const { result } = hook(fresh);
  await act(() => result.current.send("group my resources"));
  expect(refresh).toHaveBeenCalled();
});

const reopened = {
  id: "thread-2",
  messages: [{ id: "m1", role: "user" as const, content: "earlier question" }],
};

it("starts from a reopened conversation and hands it over when a run ends", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => Promise.reject(new Error("offline"))),
  );
  const onSettled = vi.fn();
  const { result } = hook(reopened, onSettled);
  expect(result.current.messages).toHaveLength(1);
  await act(() => result.current.send("and now?"));
  const saved = onSettled.mock.calls[0]?.[0] as { content: string }[];
  expect(saved.map((m) => m.content)).toEqual(["earlier question", "and now?"]);
});

const sse = (events: object[]) =>
  events.map((event) => `data: ${JSON.stringify(event)}\n\n`).join("");

function answering(events: object[]) {
  const headers = { "content-type": "text/event-stream" };
  return vi.fn(async () => new Response(sse(events), { status: 200, headers }));
}

const toolRun = [
  { type: "RUN_STARTED", threadId: "thread-3", runId: "r1" },
  { type: "TOOL_CALL_START", toolCallId: "live-1", toolCallName: "ui_navigate" },
  { type: "TOOL_CALL_ARGS", toolCallId: "live-1", delta: "{}" },
  { type: "TOOL_CALL_END", toolCallId: "live-1" },
  { type: "TOOL_CALL_RESULT", messageId: "t1", toolCallId: "live-1", content: "{}" },
  { type: "RUN_FINISHED", threadId: "thread-3", runId: "r1" },
];

const replayed = {
  id: "thread-3",
  messages: [{ id: "old", role: "tool" as const, toolCallId: "old-1", content: "{}" }],
};

it("claims a live tool result once and never one replayed from history", async () => {
  vi.stubGlobal("fetch", answering(toolRun));
  const { result } = hook(replayed);
  expect(result.current.claimLive("old-1")).toBe(false);
  await act(() => result.current.send("show only AWS"));
  expect(result.current.claimLive("live-1")).toBe(true);
  expect(result.current.claimLive("live-1")).toBe(false);
  expect(result.current.claimLive("old-1")).toBe(false);
});
