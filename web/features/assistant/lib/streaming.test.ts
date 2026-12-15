import { HttpAgent } from "@ag-ui/client";
import { afterEach, describe, expect, it, vi } from "vitest";

const EVENTS = [
  { type: "RUN_STARTED", threadId: "t", runId: "r" },
  { type: "TEXT_MESSAGE_START", messageId: "m", role: "assistant" },
  ...["Hel", "lo ", "**you**"].map((delta) => ({
    type: "TEXT_MESSAGE_CONTENT",
    messageId: "m",
    delta,
  })),
  { type: "TEXT_MESSAGE_END", messageId: "m" },
  { type: "RUN_FINISHED", threadId: "t", runId: "r" },
];

afterEach(() => vi.unstubAllGlobals());

describe("AG-UI text deltas through the BFF stream", () => {
  it("notify the subscriber once per delta, so the chat repaints progressively", async () => {
    const body = EVENTS.map((event) => `data: ${JSON.stringify(event)}\n\n`).join("");
    const headers = { "content-type": "text/event-stream" };
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(body, { headers })),
    );
    const agent = new HttpAgent({ url: "http://sld.invalid/api/assistant/ws-1" });
    const seen: string[] = [];
    agent.subscribe({
      onMessagesChanged: ({ messages }) => {
        const last = messages.at(-1);
        if (last?.role === "assistant") seen.push(String(last.content ?? ""));
      },
    });
    await agent.runAgent();
    expect(seen).toEqual(expect.arrayContaining(["Hel", "Hello ", "Hello **you**"]));
  });
});
