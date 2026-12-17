"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useState } from "react";
import { Badge, DataTable, Switch, Tabs, TabsContent, TabsList, TabsTrigger } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { HubTabs } from "@/features/shell/ui/hub-tabs";
import { ListSearch, useListSearch } from "@/features/shell/ui/list-search";
import { OpaPolicies } from "@/features/opa-policies/ui/opa-policies";
import { useTranslations } from "@/lib/i18n-client";
import { PolicyActions } from "@/features/ops/ui/policy-actions";
import { PolicyForm } from "@/features/ops/ui/policy-form";
import { RulesPanel } from "@/features/ops/ui/rules-panel";
import { PolicyHistory } from "@/features/ops/ui/policy-history";
import { LastRun } from "@/features/ops/ui/policy-runs";
import type { ListedPolicy, Policy } from "@/features/ops/types";
import { useGovernance } from "@/features/ops/lib/use-governance";

/** cost: FinOps' cost policies; security: the rest (security and governance), with OPA. */
export type PolicyScope = "security" | "cost";

const inScope = (scope: PolicyScope) => (category: string | undefined) =>
  scope === "cost" ? category === "cost" : category !== "cost";

export function PoliciesView({ scope }: { scope: PolicyScope }) {
  const qc = useQueryClient();
  const t = useTranslations("ops.opa");
  const can = usePermissions();
  const tp = useTranslations("projectTerm");
  const col = useTranslations("columns");
  const s = useTranslations("screens.policies");
  const nav = useTranslations("shell");
  const rules = useTranslations("rules");
  const { ws, api } = useGovernance();
  const { data: templates } = useQuery({
    queryKey: ["policy-templates", ws],
    queryFn: () => api.templates(),
    enabled: Boolean(ws),
  });
  const { data: policies, isLoading } = useQuery({
    queryKey: ["policies", ws],
    queryFn: () => api.list(),
    enabled: Boolean(ws),
  });
  const toggle = useMutation({
    mutationFn: (p: Policy) => api.change(p.id, { enabled: !p.enabled }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["policies"] }),
  });
  const [historyFor, setHistoryFor] = useState<number | null>(null);
  const fits = inScope(scope);
  const categoryOf = new Map((templates ?? []).map((tpl) => [tpl.key, tpl.category]));
  const scoped = (policies ?? []).filter((p) => fits(categoryOf.get(p.template_key)));
  const search = useListSearch(scoped, (p) =>
    [p.name, p.template_key, p.provider, p.region, p.squad, p.mode].join(" "),
  );

  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <BrandSpinner size={40} />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-bold text-foreground">
        {nav(scope === "cost" ? "navLabels.finops" : "navLabels.security")}
      </h1>
      {scope === "cost" ? <HubTabs active="costPolicies" hub="finops" /> : <HubTabs active="policies" hub="security" />}
      <Tabs defaultValue="governance">
        {scope === "security" ? (
          <TabsList>
            <TabsTrigger value="governance">{s("custodian")}</TabsTrigger>
            <TabsTrigger value="opa">{t("tab")}</TabsTrigger>
          </TabsList>
        ) : null}
        <TabsContent className="flex flex-col gap-4" value="opa">
          <OpaPolicies />
        </TabsContent>
        <TabsContent className="flex flex-col gap-4" value="governance">
          <RulesPanel intro={rules(scope === "cost" ? "introCost" : "introSecurity")} templates={(templates ?? []).filter((tpl) => fits(tpl.category))} />
          <details className="flex flex-col gap-4">
            <summary className="cursor-pointer text-sm font-medium">{rules("advanced")}</summary>
            <div className="flex flex-col gap-4 pt-4">
              {can({ permission: "governance:write" }) ? (
                <PolicyForm templates={(templates ?? []).filter((tpl) => fits(tpl.category))} />
              ) : null}
              <ListSearch {...search} />
              <DataTable<ListedPolicy>
                columns={[
                  { key: "id", header: col("id"), width: "48px" },
                  {
                    key: "name",
                    header: col("policy"),
                    render: (p) => (
                      <button
                        aria-expanded={historyFor === p.id}
                        className="cursor-pointer border-none bg-transparent p-0 text-left"
                        onClick={() =>
                          setHistoryFor(historyFor === p.id ? null : p.id)
                        }
                        title={s("history")}
                        type="button"
                      >
                        <span className="font-medium text-primary">{p.name}</span>
                        <span className="block font-mono text-xs text-muted-foreground">
                          {p.template_key} · {p.provider}
                          {p.region ? ` · ${p.region}` : ""}
                        </span>
                      </button>
                    ),
                  },
                  { key: "squad", header: tp("label") },
                  {
                    key: "mode",
                    header: col("mode"),
                    render: (p) => (
                      <Badge
                        variant={p.mode === "enforce" ? "destructive" : "secondary"}
                      >
                        {p.mode}
                      </Badge>
                    ),
                  },
                  {
                    key: "id",
                    header: col("lastRun"),
                    render: (p) => <LastRun run={p.last_run} />,
                  },
                  {
                    key: "enabled",
                    header: col("active"),
                    align: "center",
                    render: (p) => (
                      <Switch
                        checked={p.enabled ?? true}
                        onCheckedChange={() => toggle.mutate(p)}
                      />
                    ),
                  },
                  {
                    key: "id",
                    header: "",
                    align: "right",
                    render: (p) => <PolicyActions policy={p} />,
                  },
                ]}
                data={search.shown}
                emptyLabel={s("empty")}
                getRowKey={(p) => p.id}
                hoverable
              />
              {historyFor ? <PolicyHistory policyId={historyFor} /> : null}
            </div>
          </details>
        </TabsContent>
      </Tabs>
    </div>
  );
}
