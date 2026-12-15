"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { getTask, taskLogsUrl } from "./tasks-v2";
import { isRunning, taskLog } from "./task-log";

const POLL_MS = 3_000;

/** The task's stored state and log, polled while it runs. */
export function useTask(taskId: string | undefined) {
  const ws = useWorkspaces().current?.slug ?? "";
  return useQuery({
    queryKey: ["task", taskId],
    queryFn: () => getTask(ws, String(taskId)),
    enabled: Boolean(taskId) && Boolean(ws),
    refetchInterval: (query) => (isRunning(query.state.data?.result.state) ? POLL_MS : false),
  });
}

/** Lines the worker streams (SSE through the BFF) while the task runs. */
function useLiveLines(taskId: string | undefined, streaming: boolean) {
  const ws = useWorkspaces().current?.slug ?? "";
  const [live, setLive] = useState<{ taskId?: string; lines: string[] }>({ lines: [] });
  useEffect(() => {
    if (!taskId || !streaming || !ws) return;
    const source = new EventSource(taskLogsUrl(ws, taskId));
    source.onmessage = (event) =>
      setLive((prev) => ({
        taskId,
        lines: prev.taskId === taskId ? [...prev.lines, String(event.data)] : [String(event.data)],
      }));
    return () => source.close();
  }, [taskId, streaming, ws]);
  return live.taskId === taskId ? live.lines : [];
}

/**
 * One deployment task's log: the live stream while it runs, the stored log once it ends.
 * Opens a single EventSource, only while the task is still running.
 */
export function useDeployLog(taskId: string | undefined) {
  const task = useTask(taskId);
  const state = task.data?.result.state;
  const streaming = Boolean(taskId) && (state === undefined || isRunning(state));
  const lines = useLiveLines(taskId, streaming);
  const stored = taskLog(task.data?.result);
  return {
    state,
    running: isRunning(state),
    log: stored || lines.join("\n"),
    loading: task.isLoading,
  };
}
