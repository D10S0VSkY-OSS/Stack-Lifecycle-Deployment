"use client";

import { useEffect } from "react";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { apiBrandingStore } from "../lib/api-branding-store";
import { useAppearance } from "./appearance-provider";

/**
 * Connects the appearance to the active workspace's branding on the API. Mounted in the
 * signed-in app only: elsewhere (sign-in) the cached paint stays and nothing is fetched.
 */
export function WorkspaceBrandingSource() {
  const ws = useWorkspaces().current?.slug;
  const { connect } = useAppearance();
  useEffect(() => {
    connect(ws ? apiBrandingStore(ws) : null);
  }, [ws, connect]);
  return null;
}
