"use client";

import { useWorkflowsApi } from "../lib/use-workflows-api";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { RUNS_KEY, runKey } from "../lib/queries";

/** Advance, approve, reject, retry and cancel a run; each refreshes the list and the run. */
export function useRunActions(runId: number) {
  const workflowsApi = useWorkflowsApi();
  const qc = useQueryClient();
  const onSuccess = () => {
    void qc.invalidateQueries({ queryKey: RUNS_KEY });
    void qc.invalidateQueries({ queryKey: runKey(runId) });
  };
  const advance = useMutation({ mutationFn: () => workflowsApi.advance(runId), onSuccess });
  const approve = useMutation({ mutationFn: (key: string) => workflowsApi.approve(runId, key), onSuccess });
  const reject = useMutation({ mutationFn: (key: string) => workflowsApi.reject(runId, key), onSuccess });
  const retry = useMutation({ mutationFn: (key: string) => workflowsApi.retry(runId, key), onSuccess });
  const cancel = useMutation({ mutationFn: () => workflowsApi.cancel(runId), onSuccess });
  const error = advance.error ?? approve.error ?? reject.error ?? retry.error ?? cancel.error;
  return { advance, approve, reject, retry, cancel, error };
}
