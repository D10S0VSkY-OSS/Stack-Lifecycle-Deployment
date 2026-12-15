"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { Button } from "@sld/ui";
import { schedulesApi } from "@/features/ops/lib/schedules-v2";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import type { ScheduleV2 } from "@/lib/sld";
import { useTranslations } from "@/lib/i18n-client";
import { DeleteAction } from "./delete-action";
import { ScheduleEdit } from "./schedule-edit";

/** Row actions of a schedule: run it now, change when it runs, delete it. */
export function ScheduleActions({ schedule }: { schedule: ScheduleV2 }) {
  const t = useTranslations("ops.schedules");
  const qc = useQueryClient();
  const api = schedulesApi(useWorkspaces().current?.slug ?? "");
  const runNow = useMutation({
    mutationFn: () => api.runNow(schedule.id),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["schedules"] }),
  });
  if (!usePermissions()({ permission: "schedules:write" })) return null;
  return (
    <span className="flex flex-wrap items-center justify-end gap-1">
      <Button disabled={runNow.isPending} onClick={() => runNow.mutate()} size="sm" variant="outline">
        {t("runNow")}
      </Button>
      <ScheduleEdit schedule={schedule} />
      <DeleteAction
        body={t("deleteBody", { action: t(`actions.${schedule.action}`) })}
        invalidate={[["schedules"]]}
        path={api.path(schedule.id)}
        title={t("deleteTitle", { id: schedule.id })}
      />
      {runNow.isError ? <span className="w-full text-right text-xs text-destructive">{runNow.error.message}</span> : null}
    </span>
  );
}
