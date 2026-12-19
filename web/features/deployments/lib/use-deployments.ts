"use client";

import { useQueries, useQuery } from "@tanstack/react-query";
import { isRunning } from "@/features/deploy-logs/lib/task-log";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import type { Deployment, TaskResult } from "@/lib/sld";
import { getTask, listTasks } from "@/features/deploy-logs/lib/tasks-v2";
import { getDeployment, listDeployments } from "./v2";
import { stageOf, type DeployStage } from "./stage";

const TASK_POLL_MS = 3_000;
export type { TaskRow } from "@/features/deploy-logs/lib/tasks-v2";

/** Every deployment of the active workspace (v2); one cache for the board, logs and forms. */
export function useDeployments(refetchInterval: number | false = 10_000) {
  const ws = useWorkspaces().current?.slug ?? "";
  return useQuery({
    queryKey: ["deployments", ws],
    queryFn: () => listDeployments(ws),
    enabled: Boolean(ws),
    refetchInterval,
  });
}

/** One deployment of the active workspace, with its masked variables. `refetchInterval` also
 *  finds the runs started elsewhere (Kiboop, a schedule, another person). */
export function useDeployment(
  id: string | number | null,
  enabled = true,
  refetchInterval: number | false = false,
) {
  const ws = useWorkspaces().current?.slug ?? "";
  return useQuery({
    queryKey: ["deployment", String(id)],
    queryFn: () => getDeployment(ws, id ?? ""),
    enabled: Boolean(ws) && enabled,
    refetchInterval,
  });
}

/** Every run, newest first; shares its cache with the Tasks page. */
export function useTaskHistory() {
  const ws = useWorkspaces().current?.slug ?? "";
  return useQuery({
    queryKey: ["tasks-all", ws],
    queryFn: () => listTasks(ws),
    enabled: Boolean(ws),
    refetchInterval: 15_000,
  });
}

/**
 * shortcut: one task request per listed deployment (up to 100), also from the sidebar on
 * every page; move to a server-side status field on the list when it shows up in latency.
 *
 * Each deployment's column, from its last task's state. Shares the `["task", id]` cache
 * with the live logs, and only keeps polling the tasks that are still running.
 */
export function useDeployStages(deploys: Deployment[]): Map<number, DeployStage> {
  const ws = useWorkspaces().current?.slug ?? "";
  const results = useQueries({
    queries: deploys.map((deploy) => ({
      queryKey: ["task", deploy.task_id],
      queryFn: () => getTask(ws, deploy.task_id),
      enabled: Boolean(deploy.task_id) && Boolean(ws),
      staleTime: 30_000,
      refetchInterval: (query: { state: { data?: { result: TaskResult } } }) =>
        isRunning(query.state.data?.result.state) ? TASK_POLL_MS : false,
    })),
  });
  return new Map(deploys.map((deploy, i) => [deploy.id, stageOf(results[i]?.data?.result.state, deploy.action)]));
}

/** How many deployments sit in each column. */
export function countStages(stages: Map<number, DeployStage>): Record<DeployStage, number> {
  const counts: Record<DeployStage, number> = {
    pending: 0,
    planning: 0,
    planned: 0,
    applying: 0,
    deployed: 0,
    failed: 0,
    destroyed: 0,
  };
  for (const stage of stages.values()) counts[stage] += 1;
  return counts;
}
