"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@sld/ui";
import { Dialog } from "@sld/ui/dialog";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import type { ScheduleV2 } from "@/lib/sld";
import { schedulesApi } from "../lib/schedules-v2";
import { ScheduleBuilder, type ScheduleWhen } from "./schedule-builder";

/** Change when a schedule runs, with the same builder as a new one. */
export function ScheduleEdit({ schedule }: { schedule: ScheduleV2 }) {
  const t = useTranslations("ops.schedules");
  const common = useTranslations("common");
  const qc = useQueryClient();
  const api = schedulesApi(useWorkspaces().current?.slug ?? "");
  const [open, setOpen] = useState(false);
  const [when, setWhen] = useState<ScheduleWhen>({ cron: schedule.cron, timezone: schedule.timezone });
  const save = useMutation({
    mutationFn: () => api.change(schedule.id, when),
    onSuccess: () => {
      setOpen(false);
      void qc.invalidateQueries({ queryKey: ["schedules"] });
    },
  });
  return (
    <>
      <Button onClick={() => setOpen(true)} size="sm" variant="ghost">{t("edit")}</Button>
      <Dialog closeLabel={common("cancel")} onClose={() => setOpen(false)} open={open} title={t("editTitle", { id: schedule.id })}>
        <div className="flex flex-col gap-4">
          {open ? <ScheduleBuilder onChange={setWhen} value={when} /> : null}
          {save.isError ? <p className="text-sm text-destructive" role="alert">{save.error.message}</p> : null}
          <div className="flex justify-end gap-2">
            <Button onClick={() => setOpen(false)} variant="ghost">{common("cancel")}</Button>
            <Button disabled={save.isPending} onClick={() => save.mutate()}>{t("save")}</Button>
          </div>
        </div>
      </Dialog>
    </>
  );
}
