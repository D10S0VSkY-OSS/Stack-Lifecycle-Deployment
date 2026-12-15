import { pathId, pathKey } from "@/lib/path-id";
import { sld, sldAll, type Budget, type FinopsSummary } from "@/lib/sld";

/** A budget as /api/v2 answers it: one per project (`project` is its v1 squad name). */
interface BudgetV2 {
  id: string;
  project: string;
  amount: number;
  currency: string;
  notes: string | null;
}

interface FinopsV2 {
  rows: (Omit<FinopsSummary["rows"][number], "squad"> & { project: string })[];
  totals: Omit<FinopsSummary["totals"], "squads"> & { projects: number };
}

export const toBudget = (b: BudgetV2): Budget => ({
  id: Number(b.id),
  squad: b.project,
  amount: b.amount,
  currency: b.currency,
  notes: b.notes,
});

export const toSummary = ({ rows, totals }: FinopsV2): FinopsSummary => ({
  rows: rows.map(({ project, ...row }) => ({ ...row, squad: project })),
  totals: { budget: totals.budget, deployments: totals.deployments, spend: totals.spend, squads: totals.projects },
});

export interface BudgetCreate {
  project: string;
  amount: number;
  currency: string;
  notes: string | null;
}

/** Per-project budgets of workspace `ws` and their spend summary, in /api/v2. */
export function budgetsApi(ws: string) {
  // Resolved per call: before the workspace loads, building the client must not throw.
  const base = () => `/api/v2/workspaces/${pathKey(ws)}`;
  const one = (id: number) => `${base()}/budgets/${pathId(id)}`;
  return {
    list: async () => (await sldAll<BudgetV2>(`${base()}/budgets`)).map(toBudget),
    summary: async () => toSummary(await sld<FinopsV2>(`${base()}/finops-summary`)),
    create: (body: BudgetCreate) => sld(`${base()}/budgets`, { method: "POST", body: JSON.stringify(body) }),
    change: (id: number, amount: number) => sld(one(id), { method: "PATCH", body: JSON.stringify({ amount }) }),
    path: one,
  };
}
