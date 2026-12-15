"use client";

import { useQuery } from "@tanstack/react-query";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { clustersApi } from "./api";

/** The active workspace's clusters client. */
export const useClustersApi = () => clustersApi(useWorkspaces().current?.slug ?? "");

/** Every cluster connected to the active workspace. */
export function useClusters() {
  const ws = useWorkspaces().current?.slug ?? "";
  return useQuery({ queryKey: ["clusters", ws], queryFn: () => clustersApi(ws).list(), enabled: Boolean(ws) });
}

/** A read of one cluster, keyed by what it reads; never retried (the cluster said why). */
export function useClusterRead<T>(clusterId: string, what: readonly unknown[], read: () => Promise<T>) {
  const ws = useWorkspaces().current?.slug ?? "";
  return useQuery({
    queryKey: ["cluster", ws, clusterId, ...what],
    queryFn: read,
    enabled: Boolean(ws && clusterId),
    retry: false,
    staleTime: 10_000,
  });
}
