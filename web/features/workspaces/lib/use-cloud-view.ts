"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { saveMyView } from "./settings-api";
import { useWorkspaces, WORKSPACES_KEY } from "./use-workspaces";

export type CloudView = "unified" | "per_provider";

/** The deployments view in force (mine, else the workspace's, else unified, as the API
 * resolves it) and a way to set or drop my own. */
export function useCloudView() {
  const { current } = useWorkspaces();
  const queryClient = useQueryClient();
  const setMine = useMutation({
    mutationFn: (view: CloudView | null) => saveMyView(current?.slug ?? "", view),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: WORKSPACES_KEY }),
  });
  return {
    view: (current?.effective_cloud_view ?? "unified") as CloudView,
    mine: current?.my_cloud_view ?? null,
    setMine,
  };
}
