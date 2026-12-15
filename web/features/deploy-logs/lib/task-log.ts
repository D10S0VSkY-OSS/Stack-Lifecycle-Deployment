import type { TaskResult } from "@/lib/sld";

// DESTROYING included: deleting the record mid-destroy breaks the worker's workspace,
// so the UI blocks actions until the task resolves.
export const RUNNING_STATES = new Set([
  "PENDING",
  "STARTED",
  "PLANNING",
  "APPLYING",
  "DESTROYING",
  "RETRY",
]);

export const isRunning = (state: string | undefined) => !!state && RUNNING_STATES.has(state);

/** The task's stdout flattened (it arrives as a list of lines or a string). */
export function taskLog(task?: TaskResult): string {
  const out = task?.module?.stdout;
  if (Array.isArray(out)) return out.join("\n");
  if (typeof out === "string") return out;
  return "";
}
