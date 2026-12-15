"use client";

import type { Message } from "@ag-ui/client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";
import { useAssistantApi } from "../api";
import { useAssistantDock } from "../ui/dock-context";
import { conversationToSave, restoredMessages } from "./conversation-history";
import type { OnSettled } from "./use-assistant-agent";

export const historyKey = ["assistant-history"] as const;

/** Saves the conversation after each run; a failed save never breaks the chat. */
export function useSaveConversation(): OnSettled | undefined {
  const { history, session } = useAssistantDock();
  const { saveConversation } = useAssistantApi();
  const client = useQueryClient();
  const save = useCallback(
    async (messages: Message[]) => {
      const conversation = conversationToSave(messages);
      if (!conversation) return;
      await saveConversation(session.id, conversation).catch(() => null);
      await client.invalidateQueries({ queryKey: historyKey });
    },
    [client, session.id, saveConversation],
  );
  return history ? (messages) => void save(messages) : undefined;
}

/** The person's saved conversations, newest first. */
export function useConversationList() {
  const { listConversations, ready } = useAssistantApi();
  return useQuery({
    queryKey: historyKey,
    queryFn: listConversations,
    retry: false,
    enabled: ready,
  });
}

/** Loads a saved conversation and puts it in the chat, ready to carry on. */
export function useReopenConversation() {
  const dock = useAssistantDock();
  const { getConversation } = useAssistantApi();
  return useMutation({
    mutationFn: getConversation,
    onSuccess: (found) => {
      dock.reopen({ id: found.id, messages: restoredMessages(found.messages) });
      dock.openChat();
    },
  });
}

/** Deleting the open conversation starts a clean one, or the next save would bring it back. */
export function useDeleteConversation() {
  const dock = useAssistantDock();
  const client = useQueryClient();
  const { deleteConversation } = useAssistantApi();
  return useMutation({
    mutationFn: deleteConversation,
    onSuccess: (_done, id) => {
      if (id === dock.session.id) dock.startNew();
      return client.invalidateQueries({ queryKey: historyKey });
    },
  });
}
