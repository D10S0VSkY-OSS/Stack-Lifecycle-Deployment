"use client";

import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { governanceApi } from "./governance-v2";

/** The active workspace and its governance client. */
export function useGovernance() {
  const ws = useWorkspaces().current?.slug ?? "";
  return { ws, api: governanceApi(ws) };
}
