"use client";

import { HubTabs } from "@/features/shell/ui/hub-tabs";
import { useQuery } from "@tanstack/react-query";
import { Badge, Card, DataTable, Tabs, TabsContent, TabsList, TabsTrigger } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { BudgetRowActions, CreateBudgetCard, money } from "@/features/ops/ui/budgets";
import { RecommendationsPanel } from "@/features/ops/ui/recommendations";
import { useTranslations } from "@/lib/i18n-client";
import { budgetsApi } from "@/features/ops/lib/budgets-v2";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import type { Budget, FinopsSummary } from "@/lib/sld";

const FINOPS_FIELDS = ["squad", "deployments", "amount", "spend", "currency", "over_budget"];

export default function FinopsPage() {
  const t = useTranslations("ops.finops");
  const ta = useTranslations("assistant.ask.subjects");
  const tp = useTranslations("projectTerm");
  const col = useTranslations("columns");
  const s = useTranslations("screens.finops");
  const ws = useWorkspaces().current?.slug ?? "";
  const { data: summary, isLoading } = useQuery({
    queryKey: ["finops", ws],
    queryFn: () => budgetsApi(ws).summary(),
    enabled: Boolean(ws),
  });
  const { data: budgets } = useQuery({
    queryKey: ["budgets", ws],
    queryFn: () => budgetsApi(ws).list(),
    enabled: Boolean(ws),
  });

  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <BrandSpinner size={40} />
      </div>
    );
  }

  const totals = summary?.totals;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-bold text-foreground">{s("title")}</h1>
      </div>
      <HubTabs active="costs" hub="finops" />
      <Tabs defaultValue="overview">
        <TabsList>
          <TabsTrigger value="overview">{t("overview")}</TabsTrigger>
          <TabsTrigger value="budgets">{t("budgets")}</TabsTrigger>
          <TabsTrigger value="recommendations">{t("recommendations")}</TabsTrigger>
        </TabsList>
        <TabsContent className="flex flex-col gap-4 pt-3" value="overview">
          {totals ? (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {[
                [tp("total"), String(totals.squads)],
                [col("deployments"), String(totals.deployments)],
                [s("totalBudget"), money(totals.budget, "USD")],
                [s("estimatedSpend"), money(totals.spend, "USD")],
              ].map(([label, value]) => (
                <Card className="p-5" key={label}>
                  <p className="text-xs text-muted-foreground">{label}</p>
                  <p className="pt-1 text-2xl font-bold text-foreground">{value}</p>
                </Card>
              ))}
            </div>
          ) : null}

          <section>
            <h2 className="mb-2 text-sm font-semibold text-muted-foreground">
              {tp("budgetVsSpend")}
            </h2>
            <DataTable<FinopsSummary["rows"][number]>
              columns={[
                { key: "squad", header: tp("label") },
                { key: "deployments", header: col("deployments") },
                {
                  key: "amount",
                  header: col("budget"),
                  render: (r) => (
                    <span className="font-mono text-xs">{money(r.amount, r.currency)}</span>
                  ),
                },
                {
                  key: "spend",
                  header: col("spend"),
                  render: (r) => (
                    <span className="font-mono text-xs">{money(r.spend, r.currency)}</span>
                  ),
                },
                {
                  key: "over_budget",
                  header: col("status"),
                  render: (r) => (
                    <Badge variant={r.over_budget ? "destructive" : "default"}>
                      {r.over_budget ? s("over") : s("within")}
                    </Badge>
                  ),
                },
              ]}
              data={summary?.rows ?? []}
              emptyLabel={s("noSpend")}
              getRowKey={(r) => r.squad}
              hoverable
            />
          </section>
        </TabsContent>
        <TabsContent className="flex flex-col gap-4 pt-3" value="budgets">
          <CreateBudgetCard />
          <section>
            <h2 className="mb-2 text-sm font-semibold text-muted-foreground">
              {s("budgets")}
            </h2>
            <DataTable<Budget>
              columns={[
                { key: "id", header: col("id"), width: "48px" },
                { key: "squad", header: tp("label") },
                {
                  key: "amount",
                  header: col("amount"),
                  render: (b) => (
                    <span className="font-mono text-xs">{money(b.amount, b.currency)}</span>
                  ),
                },
                { key: "notes", header: col("notes") },
                {
                  key: "id",
                  header: "",
                  align: "right",
                  render: (b) => <BudgetRowActions budget={b} />,
                },
              ]}
              data={budgets ?? []}
              emptyLabel={s("noBudgets")}
              getRowKey={(b) => b.id}
              hoverable
            />
          </section>
        </TabsContent>
        <TabsContent className="pt-3" value="recommendations">
          <RecommendationsPanel />
        </TabsContent>
      </Tabs>
    </div>
  );
}
