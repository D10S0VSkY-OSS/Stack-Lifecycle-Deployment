import { pathKey } from "@/lib/path-id";
import { sld, sldAll, type TaskResult } from "@/lib/sld";

/** A task as /api/v2 answers it (TaskOut, plus state and output when read alone). */
export interface TaskV2 {
  id: string;
  name: string | null;
  action: string;
  deployment_id: string | null;
  project_id: string | null;
  username: string;
  created_at: string | null;
  state?: string;
  output?: TaskResult["module"];
}

/** One row of the Tasks page and the board's run history. */
export interface TaskRow {
  deploy_id: number;
  created_at: string;
  task_name: string;
  task_id: string;
  username: string;
  action: string;
}

export const tasksPath = (ws: string) => `/api/v2/workspaces/${pathKey(ws)}/tasks`;
const tasks = tasksPath;

export const toTaskRow = (t: TaskV2): TaskRow => ({
  deploy_id: Number(t.deployment_id ?? 0),
  created_at: t.created_at ?? "",
  task_name: t.name ?? "",
  task_id: t.id,
  username: t.username,
  action: t.action,
});

/** The newest `max` tasks of workspace `ws`. */
export async function listTasks(ws: string, max = 200): Promise<TaskRow[]> {
  return (await sldAll<TaskV2>(tasks(ws), 200, max)).map(toTaskRow);
}

/** A task's state and output, in the `{result}` shape the log views read. */
export async function getTask(ws: string, taskId: string): Promise<{ result: TaskResult }> {
  const task = await sld<TaskV2>(`${tasks(ws)}/${pathKey(taskId)}`);
  return { result: { state: task.state ?? "PENDING", module: task.output } };
}

/** The task's live output (SSE), through the BFF. */
export const taskLogsUrl = (ws: string, taskId: string) => `/api${tasks(ws)}/${pathKey(taskId)}/logs`;
