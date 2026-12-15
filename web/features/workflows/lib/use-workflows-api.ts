"use client";

import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { workflowsApi } from "./queries";

/** The workflows client of the active workspace. */
export const useWorkflowsApi = () => workflowsApi(useWorkspaces().current?.slug ?? "");
