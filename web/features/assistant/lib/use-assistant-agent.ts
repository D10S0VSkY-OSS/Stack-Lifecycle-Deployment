"use client";

import { HttpAgent, type Message } from "@ag-ui/client";
import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";
import { sld } from "@/lib/sld";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { assistantPaths } from "../endpoints";
import type { ChatSession } from "../ui/dock-context";

export type AssistantAgentState = {
  messages: Message[];
  running: boolean;
  /** null while fine; the AG-UI error code of the last failed run otherwise. */
  failed: string | null;
  send: (text: string) => Promise<void>;
  stop: () => void;
  /** True once per tool call whose result arrived live in this session (never on replay). */
  claimLive: (toolCallId: string) => boolean;
};

/** Called with the whole conversation once a run ends (to save it). */
export type OnSettled = (messages: Message[]) => void;

/** The BFF hop that adds the session token and streams the run back. */
export const ASSISTANT_ROUTE = "/api/assistant";
export const GENERIC_FAILURE = "ASSISTANT_FAILED";
export const MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE";
export const MODEL_NOT_CONNECTED = "MODEL_NOT_CONNECTED";

/**
 * AG-UI conversation with the assistant, through the BFF route (never the API directly).
 * Callers key the component by session, so a switch starts from that session. Each run
 * ends by refetching the page's queries: the assistant may have changed what they show.
 */
export function useAssistantAgent(
  session: ChatSession,
  onSettled?: OnSettled,
): AssistantAgentState {
  const agent = useRef<HttpAgent | null>(null);
  const settled = useRef(onSettled);
  const [messages, setMessages] = useState<Message[]>(session.messages);
  const [running, setRunning] = useState(false);
  const [failed, setFailed] = useState<string | null>(null);
  const live = useRef(new Set<string>());
  const runId = useRef<string | null>(null);
  const queries = useQueryClient();
  useEffect(() => {
    settled.current = onSettled;
  }, [onSettled]);
  useEffect(() => {
    const current = new HttpAgent({
      url: ASSISTANT_ROUTE,
      threadId: session.id,
      initialMessages: session.messages,
    });
    agent.current = current;
    // A discarded agent (remount, new session) fails its aborted run late: ignore it.
    const fail = (code: string) => {
      if (agent.current !== current) return;
      setFailed(code);
      setRunning(false);
    };
    const subscription = current.subscribe({
      // Results replayed from initialMessages (history, remount) never raise this event.
      onToolCallResultEvent: ({ event }) => void live.current.add(event.toolCallId),
      onMessagesChanged: ({ messages: next }) => setMessages([...next]),
      onRunErrorEvent: ({ event }) => fail(event.code ?? GENERIC_FAILURE),
      onRunFailed: () => fail(GENERIC_FAILURE),
    });
    return () => {
      subscription.unsubscribe();
      current.abortRun();
      setRunning(false);
    };
  }, [session]);
  const send = useCallback(
    async (text: string) => {
      const current = agent.current;
      if (!current || !text.trim()) return;
      current.addMessage({ id: crypto.randomUUID(), role: "user", content: text.trim() });
      setMessages([...current.messages]);
      setFailed(null);
      setRunning(true);
      try {
        runId.current = crypto.randomUUID();
        await current.runAgent({ runId: runId.current });
      } catch {
        if (agent.current === current) setFailed(GENERIC_FAILURE);
      } finally {
        if (agent.current === current) setRunning(false);
        // Even a run cut short by a new conversation is saved with what it got.
        settled.current?.(current.messages);
        void queries.invalidateQueries();
      }
    },
    [queries],
  );

  // Aborting the stream stops the run server-side; the explicit stop makes sure of it.
  const ws = useWorkspaces().current?.slug ?? "";
  const stop = useCallback(() => {
    agent.current?.abortRun();
    const id = runId.current;
    if (id) void sld(assistantPaths(ws).stop(id), { method: "POST" }).catch(() => null);
  }, [ws]);
  const claimLive = useCallback((toolCallId: string) => live.current.delete(toolCallId), []);
  return { messages, running, failed, send, stop, claimLive };
}
