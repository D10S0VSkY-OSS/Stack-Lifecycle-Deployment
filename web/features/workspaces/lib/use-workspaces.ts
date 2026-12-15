"use client";

import { guestEntry } from "@/features/shell/lib/guest-entry";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ProjectTermSetting } from "./project-term";

export type Workspace = {
  id: string;
  slug: string;
  name: string;
  project_term?: ProjectTermSetting;
  cloud_view?: "unified" | "per_provider";
  my_cloud_view?: "unified" | "per_provider" | null;
  effective_cloud_view?: "unified" | "per_provider";
  /** The members' default language (null: each browser's), mine, and the one in force. */
  locale?: string | null;
  my_locale?: string | null;
  effective_locale?: string;
};
type Session = { current: Workspace | null; workspaces: Workspace[] };

export const WORKSPACES_KEY = ["session", "workspaces"] as const;

/** The person's workspaces and the active one, from the BFF (cookie checked by the API). */
export function useWorkspaces() {
  const query = useQuery({
    queryKey: WORKSPACES_KEY,
    queryFn: async (): Promise<Session> => {
      const response = await fetch("/api/session/workspaces");
      if (response.status === 401) {
        window.location.assign(guestEntry(window.location.pathname));
        throw new Error("unauthorized");
      }
      if (!response.ok) throw new Error(`workspaces ${response.status}`);
      return (await response.json()) as Session;
    },
    staleTime: 60_000,
  });
  return {
    current: query.data?.current ?? null,
    workspaces: query.data?.workspaces ?? [],
    isLoading: query.isLoading,
    isSuccess: query.isSuccess,
  };
}

/** Make another workspace active; every cached answer belonged to the old one. */
export function useSwitchWorkspace() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (slug: string) => {
      const response = await fetch("/api/session/workspaces", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ slug }),
      });
      if (!response.ok) throw new Error(`switch ${response.status}`);
    },
    onSuccess: () => queryClient.resetQueries(),
  });
}
