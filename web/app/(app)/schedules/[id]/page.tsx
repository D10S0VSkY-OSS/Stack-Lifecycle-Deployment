"use client";

import { notFound } from "next/navigation";
import { isNumericId } from "@/lib/path-id";
import { useQuery } from "@tanstack/react-query";
import { use } from "react";
import { Badge, Card, DataTable } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { schedulesApi } from "@/features/ops/lib/schedules-v2";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import type { ScheduleRun } from "../../../../lib/sld";
import { useTranslations } from "@/lib/i18n-client";
import { useInfiniteList } from "@/lib/use-infinite-list";

const STATUS_VARIANT: Record<string, "default" | "secondary" | "destructive"> = {
  succeeded: "default",
  queued: "secondary",
  failed: "destructive",
  partial: "destructive",
  timed_out: "destructive",
};

export default function ScheduleDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const col = useTranslations("columns");
  const copy = useTranslations("screens.schedule");
  // A crafted id must never reach an API path.
  if (!isNumericId(id)) notFound();
  const ws = useWorkspaces().current?.slug ?? "";
  const api = schedulesApi(ws);
  const { data: schedule } = useQuery({
    queryKey: ["schedules", "one", ws, id],
    queryFn: () => api.get(id),
    enabled: Boolean(ws),
  });
  const runs = useInfiniteList<ScheduleRun>(
    ["schedule-runs", ws, id], ws ? api.runsPath(id) : "", (r) => r,
    // Los runs queued los resuelve el sweep del siguiente tick: refresco corto.
    { enabled: Boolean(ws), refetchInterval: 10_000 },
  );

  if (runs.isLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <BrandSpinner size={40} />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-bold text-foreground">
        {copy("title", { id })}
        {schedule ? (
          <span className="ml-2 text-base font-normal text-muted-foreground">
            {schedule.action} · {schedule.target_kind} {schedule.target_id}
          </span>
        ) : null}
      </h1>

      {schedule ? (
        <Card className="grid grid-cols-2 gap-x-8 gap-y-2 p-5 text-sm lg:grid-cols-4">
          <div><span className="text-muted-foreground">{copy("cron")}</span><br /><span className="font-mono">{schedule.cron}</span></div>
          <div><span className="text-muted-foreground">{copy("timezone")}</span><br />{schedule.timezone ?? "UTC"}</div>
          <div><span className="text-muted-foreground">{copy("next")}</span><br /><span className="font-mono">{schedule.next_run_at?.slice(0, 16).replace("T", " ") ?? "—"}</span></div>
          <div><span className="text-muted-foreground">{copy("source")}</span><br />{schedule.source}</div>
        </Card>
      ) : null}

      <section>
        <h2 className="mb-2 text-sm font-semibold text-muted-foreground">
          {copy("history")}
        </h2>
        <DataTable<ScheduleRun>
          columns={[
            { key: "id", header: col("run"), width: "56px" },
            {
              key: "created_at",
              header: col("fired"),
              render: (r) => (
                <span className="font-mono text-xs">
                  {r.created_at?.slice(0, 19).replace("T", " ")}
                </span>
              ),
            },
            {
              key: "trigger",
              header: col("trigger"),
              render: (r) => <Badge variant="secondary">{r.trigger}</Badge>,
            },
            {
              key: "status",
              header: col("status"),
              render: (r) => (
                <Badge variant={STATUS_VARIANT[r.status] ?? "secondary"}>{r.status}</Badge>
              ),
            },
            {
              key: "task_id",
              header: col("task"),
              render: (r) => (
                <span className="font-mono text-xs text-muted-foreground">
                  {r.task_id?.slice(0, 8) ?? "—"}
                </span>
              ),
            },
            {
              key: "due_at",
              header: col("due"),
              render: (r) => (
                <span className="font-mono text-xs text-muted-foreground">
                  {r.due_at?.slice(0, 19).replace("T", " ") ?? "—"}
                </span>
              ),
            },
            {
              key: "resolved_at",
              header: col("resolved"),
              render: (r) => (
                <span className="font-mono text-xs">
                  {r.resolved_at?.slice(11, 19) ?? "…"}
                </span>
              ),
            },
          ]}
          data={runs.items}
          emptyLabel={copy("empty")}
          getRowKey={(r) => r.id}
          hasMore={runs.hasMore}
          onEndReached={runs.loadMore}
          hoverable
        />
      </section>
    </div>
  );
}
