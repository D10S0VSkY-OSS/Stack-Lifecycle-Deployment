import type { Deployment } from "@/lib/sld";
import { deployRuns } from "./runs-api";

/** Runs a person can start on an existing deployment from the assistant or WebMCP.
 * Destroy is deliberately absent: it stays a page-only action. */
export type RunKind = "plan" | "apply";

/** The deployment's current definition, as the update endpoints expect it. */
export function currentDefinition(deploy: Deployment) {
  const variables =
    typeof deploy.variables === "string"
      ? (JSON.parse(deploy.variables || "{}") as Record<string, unknown>)
      : (deploy.variables ?? {});
  return {
    stack_branch: deploy.stack_branch ?? "",
    project_path: deploy.project_path ?? "",
    tfvar_file: deploy.tfvar_file ?? "",
    variables,
  };
}

/** Re-runs plan, or plan + apply, with the definition the deployment already has (v2
 *  runs what is stored; a new Idempotency-Key per call). */
export function runDeploy(ws: string) {
  return (kind: RunKind, deployId: number) =>
    deployRuns(ws).run(String(deployId), kind === "plan" ? "plans" : "applies");
}
