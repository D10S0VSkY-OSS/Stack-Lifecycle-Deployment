"use client";

import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { deployApi } from "./api";

/** The deployments client of the active workspace. */
export const useDeployApi = () => deployApi(useWorkspaces().current?.slug ?? "");
