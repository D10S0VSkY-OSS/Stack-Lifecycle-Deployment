import type { Message } from "@ag-ui/client";
import { HISTORY_LIMITS, type ConversationIn, type StoredMessage } from "../contracts";
import { rendererFor } from "../ui/tools/registry";
import { visibleText } from "./hidden-context";

const TITLE_CHARS = 80;

/** A message's text, whether the content is a string or a list of parts. */
export function textOf(content: unknown): string {
  if (typeof content === "string") return content;
  if (!Array.isArray(content)) return "";
  return content.map((part) => (part?.type === "text" ? String(part.text ?? "") : "")).join("");
}

const fits = (text: string) => text.length <= HISTORY_LIMITS.text;
const clip = (text: string) => text.slice(0, HISTORY_LIMITS.text);

/** What the person typed; the hidden screen context goes. */
const userText = (text: string) => clip(visibleText(text));

type Kept = Set<string>;

function assistantOf(message: Message & { role: "assistant" }, kept: Kept): StoredMessage[] {
  const calls = (message.toolCalls ?? [])
    .filter((call) => rendererFor(call.function.name) && fits(call.function.arguments))
    .slice(0, 20)
    .map((call) => ({ id: call.id, name: call.function.name, arguments: call.function.arguments }));
  calls.forEach((call) => kept.add(call.id));
  const content = clip(textOf(message.content));
  if (!content && !calls.length) return [];
  const extra = calls.length ? { tool_calls: calls } : {};
  return [{ id: message.id, role: "assistant", content, ...extra }];
}

/** Only the chat lines the portal draws: texts and the results of its tool cards. */
function storedOf(message: Message, kept: Kept): StoredMessage[] {
  if (message.role === "user")
    return [{ id: message.id, role: "user", content: userText(textOf(message.content)) }];
  if (message.role === "assistant") return assistantOf(message, kept);
  if (message.role !== "tool" || !kept.has(message.toolCallId)) return [];
  const content = textOf(message.content);
  if (!fits(content)) return [];
  const error = message.error?.slice(0, 2_000);
  return [{ id: message.id, role: "tool", content, tool_call_id: message.toolCallId, error }];
}

const sizeOf = (list: StoredMessage[]) =>
  list.reduce((sum, m) => {
    const args = (m.tool_calls ?? []).reduce((total, call) => total + call.arguments.length, 0);
    return sum + m.content.length + args;
  }, 0);
const tooBig = (list: StoredMessage[]) =>
  list.length > HISTORY_LIMITS.messages || sizeOf(list) > HISTORY_LIMITS.total;

/** Drops the oldest turns whole (a question with its answers) until the rest fits. */
function newestThatFit(list: StoredMessage[]): StoredMessage[] {
  let start = 0;
  while (start < list.length && tooBig(list.slice(start))) {
    const next = list.findIndex((m, at) => at > start && m.role === "user");
    start = next < 0 ? list.length : next;
  }
  return list.slice(start);
}

/** The first question as the person wrote it, on one line and short. */
export function titleOf(messages: Message[]): string {
  const first = messages.find((m) => m.role === "user");
  const text = visibleText(textOf(first?.content)).replace(/\s+/g, " ").trim();
  return text.length > TITLE_CHARS ? `${text.slice(0, TITLE_CHARS - 1)}…` : text;
}

/** What gets saved of a chat, or null when there is nothing worth keeping. */
export function conversationToSave(messages: Message[]): ConversationIn | null {
  const kept: Kept = new Set();
  const stored = newestThatFit(messages.flatMap((message) => storedOf(message, kept)));
  const title = titleOf(messages);
  if (!title || !stored.some((m) => m.role === "user")) return null;
  return { title, messages: stored };
}

/** A saved chat back as AG-UI messages, so the agent carries on from them. */
export function restoredMessages(stored: StoredMessage[]): Message[] {
  return stored.map((m): Message => {
    if (m.role === "tool") {
      const { id, content, tool_call_id: toolCallId = "", error } = m;
      return { id, role: "tool", content, toolCallId, ...(error ? { error } : {}) };
    }
    if (m.role === "user") return { id: m.id, role: "user", content: m.content };
    const toolCalls = (m.tool_calls ?? []).map((call) => ({
      id: call.id,
      type: "function" as const,
      function: { name: call.name, arguments: call.arguments },
    }));
    const extra = toolCalls.length ? { toolCalls } : {};
    return { id: m.id, role: "assistant", content: m.content, ...extra };
  });
}
