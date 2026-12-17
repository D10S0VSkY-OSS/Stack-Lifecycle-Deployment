"use client";

import { HubTabs } from "@/features/shell/ui/hub-tabs";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { PageHeader } from "@sld/ui/page-header";
import { useProjects } from "@/features/onboarding/lib/api";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { useInfiniteList } from "@/lib/use-infinite-list";
import type { ListedRun } from "../lib/list-view";
import { RUNS_KEY, toRun, WORKFLOWS_KEY, type RunV2 } from "../lib/queries";
import { useWorkflowsApi } from "../lib/use-workflows-api";
import { ImportDialog } from "./list/import-dialog";
import { PageActions } from "./list/page-actions";
import { RecentRuns } from "./list/recent-runs";
import { TemplateGallery } from "./list/template-gallery";
import { WorkflowList } from "./list/workflow-list";

function useListData() {
  const workflowsApi = useWorkflowsApi();
  const workflows = useQuery({ queryKey: WORKFLOWS_KEY, queryFn: workflowsApi.list });
  // The engine advances at the deploys' pace; poll while the page is open.
  const ws = useWorkspaces().current?.slug ?? "";
  const runs = useInfiniteList<RunV2, ListedRun>(
    [...RUNS_KEY, ws], ws ? workflowsApi.runsPath() : "", (r) => toRun(r),
    { enabled: Boolean(ws), pageSize: 200, refetchInterval: 10_000 },
  );
  const projects = useProjects(ws).data ?? [];
  return {
    loading: workflows.isLoading,
    workflows: workflows.data ?? [],
    runs,
    projectNames: new Map(projects.map((p) => [p.slug, p.name])),
  };
}

/** Workflows page: header, templates, the workflow cards and the latest runs. */
export function WorkflowsView() {
  const t = useTranslations("workflows");
  const tl = useTranslations("workflowList");
  const [importing, setImporting] = useState(false);
  const { loading, workflows, runs, projectNames } = useListData();
  const openImport = () => setImporting(true);
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <PageHeader
        actions={<PageActions onImport={openImport} />}
        description={tl("description")}
        title={t("title")}
      />
      <HubTabs active="workflows" hub="workflows" />
      <TemplateGallery />
      {loading ? (
        <div className="flex h-40 items-center justify-center">
          <BrandSpinner size={40} />
        </div>
      ) : (
        <>
          <WorkflowList
            onImport={openImport}
            projectNames={projectNames}
            runs={runs.items}
            workflows={workflows}
          />
          <RecentRuns hasMore={runs.hasMore} loadMore={runs.loadMore} runs={runs.items} workflowNames={new Map(workflows.map((w) => [w.id, w.name]))} />
        </>
      )}
      <ImportDialog onClose={() => setImporting(false)} open={importing} />
    </div>
  );
}
