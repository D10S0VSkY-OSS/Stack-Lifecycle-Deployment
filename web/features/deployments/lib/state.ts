import type { GeneratedConfig, StateResource } from "../types";

type Rec = Record<string, unknown>;
const isRec = (v: unknown): v is Rec => typeof v === "object" && v !== null && !Array.isArray(v);
const text = (v: unknown) => (typeof v === "string" ? v : "");

/** Managed resources of a terraform state (`/deployments/show`); data sources are skipped. */
export function stateResources(state: unknown): StateResource[] {
  const resources = isRec(state) && Array.isArray(state.resources) ? state.resources : [];
  return resources.filter(isRec).filter((r) => r.mode !== "data").flatMap((r) => {
    // provider["registry.terraform.io/hashicorp/aws"] → aws
    const provider = text(r.provider).split("/").pop()?.replace(/["\]]/g, "") ?? "";
    const instances = Array.isArray(r.instances) && r.instances.length ? r.instances : [{}];
    return instances.map((inst: unknown) => {
      const attrs = isRec(inst) && isRec(inst.attributes) ? inst.attributes : {};
      return {
        type: text(r.type),
        name: text(r.name),
        address: `${text(r.type)}.${text(r.name)}`,
        id: text(attrs.id) || text(attrs.arn) || text(attrs.name),
        provider,
      };
    });
  });
}

/** Brownfield import output stored in the deployment's last task (`/tasks/id/{task}`). */
export function generatedConfig(task: unknown): GeneratedConfig {
  const result = isRec(task) && isRec(task.result) ? task.result : {};
  const module = isRec(result.module) ? result.module : {};
  const reconcile = isRec(module.reconcile) ? module.reconcile : {};
  return {
    generated_config: text(module.generated_config),
    reconciled: Boolean(reconcile.reconciled),
    reconcile_detail: text(reconcile.detail),
  };
}
