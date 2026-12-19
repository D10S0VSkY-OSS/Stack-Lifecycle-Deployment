import type { TaskResult } from "@/lib/sld";

/** Anything else is a step of the run (PULLING, PLANNING, APPLYING…): naming the steps here
 *  froze the log, and unblocked the actions, at each one the worker added. */
const FINISHED = new Set(["SUCCESS", "FAILURE", "REVOKED"]);

export const isRunning = (state: string | undefined) => !!state && !FINISHED.has(state);

/** The task's stdout flattened (it arrives as a list of lines or a string). */
export function taskLog(task?: TaskResult): string {
  const out = task?.module?.stdout;
  if (Array.isArray(out)) return out.join("\n");
  if (typeof out === "string") return out;
  return "";
}
