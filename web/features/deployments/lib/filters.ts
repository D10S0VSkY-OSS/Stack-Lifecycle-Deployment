import type { Deployment } from "@/lib/sld";
import { engineOf, inCloud } from "./kinds";
import type { DeployStage } from "./stage";

export type BoardFilters = {
  q: string;
  env: string;
  squad: string;
  /** A board column (`DeployStage`), empty for all. */
  status: string;
  drift: boolean;
  approval: boolean;
  /** Provider tab and engine (`kinds.ts`), empty for all. */
  cloud: string;
  engine: string;
};

export const awaitingApproval = (d: Deployment) => Boolean(d.requires_approval && !d.approved);

/** Search words match name, stack, squad, environment or owner; every other filter must hold. */
export function matches(d: Deployment, f: BoardFilters, stage?: DeployStage): boolean {
  const text = `${d.name} ${d.stack_name} ${d.squad} ${d.environment} ${d.username}`.toLowerCase();
  const words = f.q.toLowerCase().split(/\s+/).filter(Boolean);
  return (
    words.every((word) => text.includes(word)) &&
    (!f.env || d.environment === f.env) &&
    (!f.squad || d.squad === f.squad) &&
    (!f.status || stage === f.status) &&
    (!f.drift || Boolean(d.drift)) &&
    (!f.approval || awaitingApproval(d)) &&
    inCloud(f.cloud)(d) &&
    (!f.engine || engineOf(d) === f.engine)
  );
}

/** Sorted distinct values of a field, for the filter selects. */
export const distinct = (deploys: Deployment[], pick: (d: Deployment) => string) =>
  [...new Set(deploys.map(pick).filter(Boolean))].sort();
