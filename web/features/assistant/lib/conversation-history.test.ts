import type { Message } from "@ag-ui/client";
import { describe, expect, it } from "vitest";
import { conversationToSave, restoredMessages, titleOf } from "./conversation-history";
import { withContext } from "./hidden-context";

const chart = {
  id: "c1",
  type: "function" as const,
  function: { name: "ui_propose_chart", arguments: "{}" },
};
const lookup = {
  id: "c2",
  type: "function" as const,
  function: { name: "sld_deployments_query", arguments: '{"rows":1}' },
};

const chat: Message[] = [
  { id: "s", role: "system", content: "secret prompt" },
  {
    id: "u1",
    role: "user",
    content: withContext("Explain this", "row data"),
  },
  { id: "a1", role: "assistant", content: "Here", toolCalls: [chart, lookup] },
  { id: "t1", role: "tool", content: "drawn", toolCallId: "c1" },
  { id: "t2", role: "tool", content: "raw rows", toolCallId: "c2" },
];

describe("conversationToSave", () => {
  it("keeps what the chat shows and drops prompts, data lookups and hidden rows", () => {
    const saved = conversationToSave(chat);
    expect(saved?.title).toBe("Explain this");
    expect(saved?.messages.map((m) => m.id)).toEqual(["u1", "a1", "t1"]);
    const question = saved?.messages[0]?.content ?? "";
    expect(question).toBe("Explain this");
    expect(question).not.toContain("row data");
    expect(saved?.messages[1]?.tool_calls?.map((c) => c.name)).toEqual(["ui_propose_chart"]);
  });

  it("saves nothing before the first question", () => {
    expect(conversationToSave([])).toBeNull();
  });

  it("drops the oldest turns whole when the conversation is too long", () => {
    const long: Message[] = Array.from({ length: 60 }, (_, n): Message[] => [
      { id: `u${n}`, role: "user", content: `question ${n}` },
      { id: `a${n}`, role: "assistant", content: "x".repeat(4_000) },
    ]).flat();
    const saved = conversationToSave(long);
    expect(saved?.title).toBe("question 0");
    expect(saved?.messages[0]?.role).toBe("user");
    expect(saved?.messages.at(-1)?.id).toBe("a59");
    expect(saved?.messages.length).toBeLessThanOrEqual(100);
  });
});

it("titles a conversation with its first question, short and on one line", () => {
  const title = titleOf([{ id: "u", role: "user", content: `  many\n${"word ".repeat(40)}` }]);
  expect(title.length).toBe(80);
  expect(title.startsWith("many word")).toBe(true);
});

it("restores saved messages with their tool cards", () => {
  const saved = conversationToSave(chat);
  const back = restoredMessages(saved?.messages ?? []);
  const answer = back[1];
  expect(answer?.role === "assistant" && answer.toolCalls?.[0]?.function.name).toBe(
    "ui_propose_chart",
  );
  expect(back[2]).toMatchObject({ role: "tool", toolCallId: "c1" });
});
