"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { webhooksApi } from "./webhooks-v2";

export const WEBHOOKS_KEY = "webhooks";
export const TRIGGERS_KEY = "webhook-triggers";

/** The active workspace's client, and whether the person may change its webhooks. */
export function useWebhooksApi() {
  const ws = useWorkspaces().current?.slug ?? "";
  const canWrite = usePermissions()({ permission: "integrations:write", workspace: true });
  return { ws, api: webhooksApi(ws), canWrite };
}

/** A change that refreshes the lists under `key`. */
export function useChange<V, R>(key: string, mutationFn: (value: V) => Promise<R>) {
  const qc = useQueryClient();
  return useMutation({ mutationFn, onSuccess: () => void qc.invalidateQueries({ queryKey: [key] }) });
}
