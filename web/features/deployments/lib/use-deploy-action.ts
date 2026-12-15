"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";

type Action = { key: string; run: () => Promise<unknown>; then?: () => void };

/**
 * One mutation for every action on a deployment: tracks which one is running and the last
 * error, then refreshes the deployment and its task.
 */
export function useDeployAction(id: string) {
  const qc = useQueryClient();
  const mutation = useMutation({
    mutationFn: (action: Action) => action.run(),
    onSuccess: (_data, action) => {
      void qc.invalidateQueries({ queryKey: ["deployment", id] });
      void qc.invalidateQueries({ queryKey: ["task"] });
      action.then?.();
    },
  });
  return {
    run: (key: string, run: () => Promise<unknown>, then?: () => void) =>
      mutation.mutate({ key, run, then }),
    pending: mutation.isPending ? mutation.variables.key : null,
    error: mutation.error,
  };
}

export type DeployAction = ReturnType<typeof useDeployAction>;
