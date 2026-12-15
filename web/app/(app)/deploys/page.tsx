"use client";

import Link from "next/link";
import { Suspense, useSyncExternalStore } from "react";
import { Button } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { EmptyState } from "@sld/ui/empty-state";
import { PageHeader } from "@sld/ui/page-header";
import { Plus } from "lucide-react";
import { matches } from "@/features/deployments/lib/filters";
import { useDeployStages, useDeployments } from "@/features/deployments/lib/use-deployments";
import { DeployBoard } from "@/features/deployments/ui/deploy-board";
import { DeployList } from "@/features/deployments/ui/deploy-list";
import { FilterBar } from "@/features/deployments/ui/filter-bar";
import { useBoardFilters } from "@/features/deployments/ui/use-board-filters";
import { CloudScope } from "@/features/deployments/ui/cloud-scope";
import { exportCsv } from "@/lib/csv";
import { toCsvRow } from "@/features/deployments/lib/v2";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useTranslations } from "@/lib/i18n-client";

const DEPLOY = { permission: "deployments:write" };

const noop = () => () => {};
/** Fields the assistant gets about each deployment: no variables (they may hold secrets). */
const DEPLOY_FIELDS = [
  "id",
  "name",
  "stack_name",
  "environment",
  "squad",
  "action",
  "username",
  "updated_at",
  "drift",
];
/** False while hydrating: the boundary hydrates late, when the cache may already hold data. */
const useHydrated = () =>
  useSyncExternalStore(
    noop,
    () => true,
    () => false,
  );

function DeploymentsView() {
  const hydrated = useHydrated();
  const t = useTranslations("deployments");
  const query = useDeployments();
  const all = query.data ?? [];
  const stages = useDeployStages(all);
  const state = useBoardFilters();
  const shown = all.filter((d) => matches(d, state.filters, stages.get(d.id)));
  if (query.isLoading || !hydrated)
    return (
      <div className="flex h-64 items-center justify-center">
        <BrandSpinner size={40} />
      </div>
    );
  if (all.length === 0) return <EmptyState title={t("empty")} />;
  return (
    <>
      <FilterBar
        deploys={all}
        shown={shown.length}
        state={state}
        updatedAt={query.dataUpdatedAt}
      />
      {state.view === "list" ? (
        <DeployList deploys={shown} stages={stages} />
      ) : (
        <DeployBoard deploys={shown} stages={stages} />
      )}
    </>
  );
}

export default function DeploysPage() {
  const t = useTranslations("deployments");
  const can = usePermissions();
  const tOutputs = useTranslations("deploys");
  const { data } = useDeployments();
  return (
    <div className="flex min-w-0 flex-col gap-5">
      <PageHeader
        actions={
          <>
            <Button
              onClick={() => exportCsv("deployments.csv", (data ?? []).map(toCsvRow))}
              variant="outline"
            >
              {t("export")}
            </Button>
            <Link className="sld-btn sld-btn-outline no-underline" href="/deploys/outputs">
              {tOutputs("outputs.link")}
            </Link>
            {can(DEPLOY) ? (
              <Link className="sld-btn sld-btn-cta no-underline" href="/deploys/new">
                <Plus aria-hidden size={16} />
                {t("new")}
              </Link>
            ) : null}
          </>
        }
        title={t("title")}
      />
      <Suspense>
        <CloudScope />
      </Suspense>
      <Suspense>
        <DeploymentsView />
      </Suspense>
    </div>
  );
}
