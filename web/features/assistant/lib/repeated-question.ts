import type { Message } from "@ag-ui/client";
import { TOOL_PREFIX, TOOLS } from "../endpoints";
import { textOf } from "./conversation-history";

const ASKS = new Set([TOOLS.askChoice, `${TOOL_PREFIX}${TOOLS.askChoice}`]);

/** Models sometimes ask the same thing twice in one answer: only the first card is drawn. */
export function askedAlready(all: Message[], callId: string): boolean {
  const results = new Map(
    all.flatMap((m) => (m.role === "tool" ? [[m.toolCallId, textOf(m.content)] as const] : [])),
  );
  let seen = new Set<string>();
  for (const message of all) {
    if (message.role === "user") seen = new Set();
    if (message.role !== "assistant") continue;
    for (const call of message.toolCalls ?? []) {
      const result = ASKS.has(call.function.name) ? results.get(call.id) : undefined;
      if (call.id === callId) return result !== undefined && seen.has(result);
      if (result !== undefined) seen.add(result);
    }
  }
  return false;
}
