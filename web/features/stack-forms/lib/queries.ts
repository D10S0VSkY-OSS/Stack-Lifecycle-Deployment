"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { sld } from "@/lib/sld";
import { pathId, pathKey } from "@/lib/path-id";
import { useStacks } from "@/features/stacks/lib/queries";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import type { StackFormSchema } from "../types";

/** /api/v2 paths of the active workspace's stacks. */
function useStacksBase() {
  const ws = useWorkspaces().current?.slug ?? "";
  // Resolved per call: before the workspace loads, rendering must not throw.
  return { ws, base: () => `/api/v2/workspaces/${pathKey(ws)}/stacks` };
}

export function useStackForm(stackId: number | undefined) {
  const { ws, base } = useStacksBase();
  return useQuery({
    queryKey: ["stack-form", stackId],
    queryFn: () => sld<StackFormSchema>(`${base()}/${pathId(stackId ?? "")}/form`),
    enabled: stackId !== undefined && Boolean(ws),
  });
}

/** Id of a stack known only by name (deployments carry the name). */
export const useStackIdByName = (name: string | undefined) =>
  useStacks().data?.find((s) => s.stack_name === name)?.id;

export function useSaveStackForm(stackId: number) {
  const qc = useQueryClient();
  const { base } = useStacksBase();
  return useMutation({
    mutationFn: (form: Pick<StackFormSchema, "sections" | "fields">) =>
      sld<StackFormSchema>(`${base()}/${pathId(stackId)}/form`, { method: "PUT", body: JSON.stringify(form) }),
    onSuccess: (saved) => qc.setQueryData(["stack-form", stackId], saved),
  });
}

/** Where to read variables.tf from before the stack exists. */
export interface PreviewSource {
  git_repo: string;
  branch: string;
  project_path: string;
  iac_type: string;
  engine_options: Record<string, unknown>;
  squad_access: string[];
}

export function usePreviewVariables() {
  const { base } = useStacksBase();
  return useMutation({
    mutationFn: (source: PreviewSource) =>
      sld<StackFormSchema>(`${base()}/variables-previews`, { method: "POST", body: JSON.stringify(source) }),
  });
}
