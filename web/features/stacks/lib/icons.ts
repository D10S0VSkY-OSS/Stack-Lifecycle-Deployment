/** Icons a stack may show; mirrors sld-api-backend/src/stacks/domain/icons.py. */
export const CLOUD_ICONS = [
  "aws", "azure", "gcp", "kubernetes", "cloudflare", "digitalocean", "docker", "helm", "hetzner", "openstack",
] as const;
export const GENERIC_ICONS = [
  "network", "database", "storage", "compute", "queue", "security", "monitoring", "serverless", "container",
  "globe", "box",
] as const;
export const STACK_ICONS = [...CLOUD_ICONS, ...GENERIC_ICONS] as const;
export type StackIconKey = (typeof STACK_ICONS)[number];

export const isStackIcon = (key: string | null | undefined): key is StackIconKey =>
  (STACK_ICONS as readonly string[]).includes(key ?? "");

const PROVIDERS = ["aws", "azure", "gcp"] as const;

/** Icon a stack shows when none was picked: its cloud, read from the name prefix
 *  (aws-vpc, gcp_bucket), else null and the engine's logo is drawn. */
export function inferredIcon(stackName: string): StackIconKey | null {
  const prefix = stackName.toLowerCase().split(/[-_]/)[0];
  return PROVIDERS.find((p) => p === prefix) ?? null;
}

/** The icon to draw: the stored one when valid, else the inferred one. */
export function iconOf(stack: { icon?: string | null; stack_name: string }): StackIconKey | null {
  return isStackIcon(stack.icon) ? stack.icon : inferredIcon(stack.stack_name);
}

/** Keys whose label (in `labelOf`) or key contains the query, case-insensitive. */
export function searchIcons(query: string, labelOf: (key: StackIconKey) => string): StackIconKey[] {
  const q = query.trim().toLowerCase();
  return STACK_ICONS.filter((key) => !q || key.includes(q) || labelOf(key).toLowerCase().includes(q));
}
