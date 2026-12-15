"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useRef } from "react";
import { applyOverviewChange, type OverviewChange, type Undo } from "../lib/overview-changes";
import { useDashboardsApi } from "./use-dashboards-api";

/** Saves an Overview change (from the assistant), refreshes every open board and returns
 * the undo, which refreshes them too. */
export function useOverviewEditor() {
  const api = useDashboardsApi();
  const latest = useRef(api); // the client is rebuilt each render; the callback stays put
  latest.current = api;
  const client = useQueryClient();
  return useCallback(
    async (change: OverviewChange): Promise<Undo> => {
      const boards = await latest.current.listDashboards();
      const overview = boards.find((board) => board.kind === "insight");
      if (!overview) throw new Error("this workspace has no Overview board");
      const refresh = () => client.invalidateQueries({ queryKey: ["dashboard"] });
      const undo = await applyOverviewChange(latest.current, overview, change);
      await refresh();
      return async () => {
        await undo();
        await refresh();
      };
    },
    [client],
  );
}
