"use client";

import { HubTabs } from "@/features/shell/ui/hub-tabs";
import Link from "next/link";
import { CopyValue } from "@/features/shell/ui/copy-value";
import { Badge, DataTable } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { ListSearch, useListSearch } from "@/features/shell/ui/list-search";
import { tasksPath, toTaskRow, type TaskRow, type TaskV2 } from "@/features/deploy-logs/lib/tasks-v2";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useInfiniteList } from "@/lib/use-infinite-list";
import { exportCsv } from "../../../lib/csv";
import { useTranslations } from "@/lib/i18n-client";

const ACTION_VARIANT: Record<string, "default" | "secondary" | "destructive"> = {
  Apply: "default",
  Plan: "secondary",
  Destroy: "destructive",
  Delete: "destructive",
};

export default function TasksPage() {
  const ws = useWorkspaces().current?.slug ?? "";
  const list = useInfiniteList<TaskV2, TaskRow>(["tasks-pages", ws], tasksPath(ws), toTaskRow, { enabled: Boolean(ws) });
  const { items: data, isLoading } = list;
  const col = useTranslations("columns");
  const common = useTranslations("common");
  const s = useTranslations("screens.tasks");
  const search = useListSearch(data ?? [], (t) => `${t.task_name} ${t.action} ${t.username} ${t.task_id}`);

  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <BrandSpinner size={40} />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold text-foreground">{s("title")}</h1>
        <button
          className="cursor-pointer rounded-md border border-border bg-transparent px-3 py-1.5 text-sm hover:bg-accent"
          onClick={() => exportCsv("tasks.csv", data ?? [])}
          type="button"
        >
          {common("exportCsv")}
        </button>
      </div>
      <HubTabs active="tasks" hub="admin" />
      <ListSearch {...search} />
      <DataTable<TaskRow>
        columns={[
          {
            key: "created_at",
            header: col("when"),
            render: (t) => (
              <span className="font-mono text-xs">
                {t.created_at.slice(0, 19).replace("T", " ")}
              </span>
            ),
          },
          {
            key: "task_name",
            header: col("task"),
            render: (t) => (
              <Link
                className="font-medium text-primary no-underline hover:underline"
                href={`/deploys/${String(t.deploy_id)}`}
              >
                {t.task_name}
              </Link>
            ),
          },
          {
            key: "action",
            header: col("action"),
            render: (t) => (
              <Badge variant={ACTION_VARIANT[t.action] ?? "secondary"}>{t.action}</Badge>
            ),
          },
          { key: "username", header: col("user") },
          {
            key: "task_id",
            header: col("taskId"),
            render: (t) => (
              <CopyValue value={t.task_id}>
                <Link
                  className="font-mono text-xs text-primary no-underline hover:underline"
                  href={`/tasks/${encodeURIComponent(t.task_id)}`}
                >
                  {t.task_id.slice(0, 8)}
                </Link>
              </CopyValue>
            ),
          },
        ]}
        data={search.shown}
        emptyLabel={s("empty")}
        hasMore={list.hasMore}
        onEndReached={list.loadMore}
        getRowKey={(t) => t.task_id}
        hoverable
      />
    </div>
  );
}
