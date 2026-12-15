"use client";

import { useQuery } from "@tanstack/react-query";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { integrationsApi } from "./integrations-v2";

/** The active workspace's integrations client. */
export const useIntegrationsApi = () => integrationsApi(useWorkspaces().current?.slug ?? "");

/** Every integration of the active workspace. */
export function useIntegrations() {
  const ws = useWorkspaces().current?.slug ?? "";
  return useQuery({
    queryKey: ["integrations", ws],
    queryFn: () => integrationsApi(ws).list(),
    enabled: Boolean(ws),
  });
}
