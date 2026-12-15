"use client";

import { withContext } from "../lib/hidden-context";
import { useAssistantDock } from "./dock-context";

/** Sends a question with hidden page context; the panel opens beside `at` when given. */
export function useAskAssistant() {
  const dock = useAssistantDock();
  return (question: string, context: string, at?: HTMLElement | null) =>
    dock.ask(withContext(question, context), at?.getBoundingClientRect());
}
