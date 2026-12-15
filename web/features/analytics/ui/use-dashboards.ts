"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useDashboardsApi } from "./use-dashboards-api";
import type { Dashboard } from "../contracts";
import { boardKeys } from "./use-board";

export function useDashboards() {
  const { listDashboards } = useDashboardsApi();
  return useQuery({ queryKey: boardKeys.server, queryFn: listDashboards, retry: false });
}

/** The board asked for in `?board=`, else the shared insights board, else the first. */
export function chosenBoard(boards: Dashboard[], wanted: string | null): Dashboard | undefined {
  return (
    boards.find((board) => board.id === wanted) ??
    boards.find((board) => board.kind === "insight") ??
    boards[0]
  );
}

/** A change to dashboards; every board query is refreshed after it. */
export function useBoardChange<A, R>(
  change: (args: A) => Promise<R>,
  onDone?: (result: R) => void,
) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: change,
    onSuccess: async (result) => {
      await client.invalidateQueries({ queryKey: ["dashboard"] });
      onDone?.(result);
    },
  });
}
