"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useTranslations } from "@/lib/i18n-client";
import { RUNS_KEY, WORKFLOWS_KEY } from "../../lib/queries";
import { useWorkflowsApi } from "../../lib/use-workflows-api";
import type { WorkflowDef } from "../../types";

/** Launch (plan/apply/destroy), duplicate and delete one workflow from the list. */
export function useWorkflowMutations(workflow: WorkflowDef, done: () => void) {
  const workflowsApi = useWorkflowsApi();
  const t = useTranslations("workflowList");
  const qc = useQueryClient();
  const router = useRouter();
  const refreshList = () => void qc.invalidateQueries({ queryKey: WORKFLOWS_KEY });
  const launch = useMutation({
    mutationFn: (action: string) => workflowsApi.launch(workflow.id, action),
    onSuccess: (run) => {
      void qc.invalidateQueries({ queryKey: RUNS_KEY });
      router.push(`/workflows/runs/${String(run.id)}`);
    },
    onSettled: done,
  });
  const duplicate = useMutation({
    mutationFn: () =>
      workflowsApi.create({
        name: t("copyName", { name: workflow.name }),
        squad: workflow.squad,
        description: workflow.description ?? "",
        definition: workflow.definition,
      }),
    onSuccess: refreshList,
  });
  const remove = useMutation({
    mutationFn: () => workflowsApi.remove(workflow.id),
    onSuccess: refreshList,
    onSettled: done,
  });
  const error = launch.error ?? duplicate.error ?? remove.error;
  return { launch, duplicate, remove, error };
}
