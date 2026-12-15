"use client";

import { useQuery } from "@tanstack/react-query";
import { DataTable } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { pathKey } from "@/lib/path-id";
import { sld } from "@/lib/sld";

type Row = Record<string, unknown>;
type Advice = Record<string, Row[] | string | undefined>;
type AccountAdvice = {
  account_id: string;
  account_name: string;
  provider: "aws" | "gcp";
  advice: Advice;
  error: string | null;
};

const COLUMNS: Record<string, [string, string][]> = {
  rightsizing: [["action", "action"], ["resource_id", "resource"], ["instance_type", "instanceType"], ["monthly_savings", "monthly"]],
  savings_plans: [["estimated_monthly_savings", "monthly"], ["estimated_savings_pct", "pct"], ["hourly_commitment", "hourly"], ["currency", "currency"]],
  trusted_advisor: [["name", "check"], ["status", "status"], ["flagged", "flagged"]],
  recommendations: [["type", "type"], ["description", "description"]],
};

/** One recommendation list as a table, with the source's error under it. */
function RecTable({ source, rows, error }: { source: string; rows?: Row[]; error?: string }) {
  const t = useTranslations("ops.finops");
  return (
    <section className="flex flex-col gap-2">
      <h4 className="text-sm font-semibold">{t(`sources.${source}`)}</h4>
      {rows?.length ? (
        <DataTable<Row>
          columns={COLUMNS[source].map(([key, label]) => ({ key, header: t(`cols.${label}`) }))}
          data={rows}
          getRowKey={(_, i) => i}
        />
      ) : (
        <p className="text-sm text-muted-foreground">{t("none")}</p>
      )}
      {error ? <p className="text-xs text-muted-foreground">{error}</p> : null}
    </section>
  );
}

function AccountSection({ account }: { account: AccountAdvice }) {
  const sources = Object.keys(COLUMNS).filter((s) => Array.isArray(account.advice[s]));
  return (
    <section className="flex flex-col gap-3">
      <h3 className="text-base font-semibold">{account.account_name} · {account.provider.toUpperCase()}</h3>
      {account.error ? <p className="text-sm text-destructive">{account.error}</p> : null}
      {sources.map((source) => (
        <RecTable
          error={account.advice[`${source}_error`] as string | undefined}
          key={source}
          rows={account.advice[source] as Row[]}
          source={source}
        />
      ))}
    </section>
  );
}

/** FinOps recommendations tab: each cloud account of the workspace, read with its own credentials. */
export function RecommendationsPanel() {
  const t = useTranslations("ops.finops");
  const ws = useWorkspaces().current?.slug;
  const { data, error, isLoading } = useQuery({
    queryKey: ["v2", ws, "cost-recommendations"],
    queryFn: () => sld<{ items: AccountAdvice[] }>(`/api/v2/workspaces/${pathKey(ws ?? "")}/cost-recommendations`),
    enabled: Boolean(ws),
    staleTime: 5 * 60_000,
    retry: false,
  });
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-muted-foreground">{t("recsIntro")}</p>
      {isLoading ? (
        <p className="flex items-center gap-2 text-sm text-muted-foreground" role="status"><BrandSpinner size={18} /> {t("recsLoading")}</p>
      ) : null}
      {error ? <p className="text-sm text-destructive">{t("recsFailed", { error: error.message })}</p> : null}
      {data && !data.items.length ? <p className="text-sm text-muted-foreground">{t("noAccounts")}</p> : null}
      {data?.items.map((account) => <AccountSection account={account} key={account.account_id} />)}
    </div>
  );
}
