"use client";

import type { Message } from "@ag-ui/client";
import { createContext, useContext, useMemo, useState, type ReactNode } from "react";
import type { Box } from "../lib/drag-position";

export type Section = "chat" | "notices" | "history";

/** The conversation on screen: its AG-UI thread id and what it already holds. */
export type ChatSession = { id: string; messages: Message[] };

const freshSession = (): ChatSession => ({ id: crypto.randomUUID(), messages: [] });

type DockApi = {
  /** Conversations are saved and can be reopened. */
  history: boolean;
  session: ChatSession;
  /** A clean conversation; the current one stays in the history. */
  startNew: () => void;
  reopen: (session: ChatSession) => void;
  /** Remembers the talk so far: the chat moves between the panel and the create page. */
  keep: (messages: Message[]) => void;
  open: boolean;
  /** A prompt waiting to be sent when the chat mounts (from "ask about this" buttons). */
  pendingPrompt: string | null;
  /** What the panel opens beside for that prompt (a chart), instead of by the launcher. */
  beside: Box | null;
  toggle: () => void;
  /** Open the panel on the chat tab (sidebar "Nuevo chat" and recent conversations). */
  openChat: () => void;
  close: () => void;
  ask: (prompt: string, beside?: Box) => void;
  clearPrompt: () => void;
  /** The tab the panel shows: the chat, the notices or the history. */
  section: Section;
  setSection: (section: Section) => void;
  /** Open the panel on the notices tab (from the speech bubble). */
  showNotices: () => void;
  /** The assistant is writing a reply (the mascot works while it lasts). */
  running: boolean;
  setRunning: (running: boolean) => void;
};

const DockContext = createContext<DockApi | null>(null);

/** The conversation on screen; a new one gets a fresh thread id. */
function useChatSession() {
  const [session, setSession] = useState(freshSession);
  return useMemo(
    () => ({
      session,
      startNew: () => setSession(freshSession()),
      reopen: setSession,
      // In place on purpose: a new session object would restart the agent mid-talk.
      keep: (messages: Message[]) => void (session.messages = messages),
    }),
    [session],
  );
}

type ProviderProps = { history?: boolean; children: ReactNode };

export function AssistantDockProvider(props: ProviderProps) {
  const { history = true, children } = props;
  const chat = useChatSession();
  const [open, setOpen] = useState(false);
  const [pendingPrompt, setPendingPrompt] = useState<string | null>(null);
  const [beside, setBeside] = useState<Box | null>(null);
  const [running, setRunning] = useState(false);
  const [section, setSection] = useState<Section>("chat");
  const api = useMemo<DockApi>(
    () => ({
      history,
      ...chat,
      open,
      pendingPrompt,
      beside,
      toggle: () => (setBeside(null), setOpen((value) => !value)),
      openChat: () => (setSection("chat"), setBeside(null), setOpen(true)),
      close: () => setOpen(false),
      ask: (prompt, at) => {
        setSection("chat");
        setPendingPrompt(prompt);
        setBeside(at ?? null);
        setOpen(true);
      },
      clearPrompt: () => setPendingPrompt(null),
      section,
      setSection,
      showNotices: () => (setSection("notices"), setBeside(null), setOpen(true)),
      running,
      setRunning,
    }),
    [history, chat, open, pendingPrompt, beside, running, section],
  );
  return <DockContext.Provider value={api}>{children}</DockContext.Provider>;
}

export function useAssistantDock(): DockApi {
  const api = useContext(DockContext);
  if (!api) throw new Error("useAssistantDock needs an AssistantDockProvider");
  return api;
}
