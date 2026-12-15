"use client";

import { useSearchParams } from "next/navigation";
import { useEffect, type Dispatch, type SetStateAction } from "react";
import type { Panel } from "./deploy-actions";

/** Panels a link (or the assistant) may open with `?panel=`. */
const FROM_PARAM: Record<string, Panel> = {
  outputs: "outputs",
  resources: "resources",
};
export const TASK_LOG_ID = "task-log";

/**
 * Opens the panel named in the URL once the deployment is on screen; `?panel=logs`
 * brings the task log into view instead.
 */
export function usePanelParam(
  setPanel: Dispatch<SetStateAction<Panel | null>>,
  ready: boolean,
) {
  const asked = useSearchParams().get("panel");
  useEffect(() => {
    if (!ready || !asked) return;
    const panel = FROM_PARAM[asked];
    if (panel) setPanel(panel);
    else if (asked === "logs")
      document.getElementById(TASK_LOG_ID)?.scrollIntoView({ block: "start" });
  }, [asked, ready, setPanel]);
}
