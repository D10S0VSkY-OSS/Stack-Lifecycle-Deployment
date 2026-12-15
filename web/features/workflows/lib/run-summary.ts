import { isIacScan } from "@/features/records/lib/scan-model";

export interface RunDeployment {
  id: number;
  name: string;
  stack_name: string;
  environment: string;
  cost?: { monthly?: number; currency?: string } | null;
}

export interface ScanRow {
  id: number;
  scanner: string;
  target: string | null;
  fail_count: number | null;
}

/** Run totals like the legacy run view: summed monthly cost of its deployments and
 * failing findings of the latest IaC scan of each stack it touches. */
export function runTotals(deploys: RunDeployment[], scans: ScanRow[]) {
  let cost = 0;
  let currency = "USD";
  for (const d of deploys) {
    if (typeof d.cost?.monthly === "number") {
      cost += d.cost.monthly;
      currency = d.cost.currency ?? currency;
    }
  }
  const stacks = new Set(deploys.map((d) => d.stack_name));
  const latest = new Map<string, ScanRow>();
  for (const s of [...scans].sort((a, b) => a.id - b.id)) {
    if (isIacScan(s.scanner) && s.target && stacks.has(s.target)) latest.set(s.target, s);
  }
  const issues = [...latest.values()].reduce((sum, s) => sum + (s.fail_count ?? 0), 0);
  return { cost: Math.round(cost * 100) / 100, currency, issues };
}
