import type { Deployment } from "@/lib/sld";

/** The last OPA decision stopped this deployment (denied, OPA down or a tampered plan). */
export function policyBlocked(deploy: Pick<Deployment, "policy_decision">): boolean {
  const decision = deploy.policy_decision?.decision;
  return decision !== undefined && decision !== "allowed";
}
