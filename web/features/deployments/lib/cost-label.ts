import type { Deployment } from "@/lib/sld";

export type CostLabel =
  | { kind: "none" }
  | { kind: "usage" }
  | { kind: "amount"; monthly: number; currency: string; unpriced: number };

/** What a card says about the plan's monthly cost: a figure, "depends on usage" when
 *  everything priced is pay-per-use, or "no estimate" when nothing was estimated. */
export function costLabel(cost: Deployment["cost"]): CostLabel {
  const monthly = cost?.monthly;
  if (typeof monthly !== "number") return { kind: "none" };
  const unpriced = cost?.unpriced_count ?? 0;
  if (monthly === 0 && (unpriced > 0 || (cost?.usage_priced ?? 0) > 0)) return { kind: "usage" };
  return { kind: "amount", monthly, currency: cost?.currency ?? "USD", unpriced };
}
