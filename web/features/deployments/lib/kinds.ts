import type { Deployment } from "@/lib/sld";

/** The API's derived clouds and engines (sld-api-backend/src/deploy/domain/cloud.py). */
export const CLOUDS = ["aws", "gcp", "azure", "vps", "kubernetes", "vsphere", "other"] as const;
export const ENGINES = [
  "terraform",
  "tofu",
  "terragrunt",
  "pulumi",
  "cloudformation",
  "cdk",
  "ansible",
  "helm",
  "kustomize",
] as const;

export type Cloud = (typeof CLOUDS)[number];
export type Engine = (typeof ENGINES)[number];
export type CloudView = "unified" | "per_provider";

export const cloudOf = (d: Deployment): Cloud =>
  (CLOUDS as readonly string[]).includes(d.cloud ?? "") ? (d.cloud as Cloud) : "other";

export const engineOf = (d: Deployment): Engine =>
  (ENGINES as readonly string[]).includes(d.engine ?? "") ? (d.engine as Engine) : "terraform";

export function cloudCounts(deploys: Deployment[]): Record<Cloud, number> {
  const counts = Object.fromEntries(CLOUDS.map((c) => [c, 0])) as Record<Cloud, number>;
  for (const d of deploys) counts[cloudOf(d)] += 1;
  return counts;
}

/** The tabs to show: those with deployments, the active one, or every one when asked. */
export function visibleClouds(
  counts: Record<Cloud, number>,
  active: string,
  all: boolean,
): Cloud[] {
  return CLOUDS.filter((c) => all || counts[c] > 0 || c === active);
}

export const inCloud = (cloud: string) => (d: Deployment) => !cloud || cloudOf(d) === cloud;
