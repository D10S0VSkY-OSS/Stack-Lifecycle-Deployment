"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@sld/ui";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { useLogsPanel } from "@/features/deploy-logs/ui/logs-context";
import { useTranslations } from "@/lib/i18n-client";
import type { ResourceRow } from "../lib/api";
import { useClustersApi } from "../lib/use-clusters";

type Props = { clusterId: string; row: ResourceRow; canOperate: boolean; canExec: boolean };

/** A pod's logs and console in the logs panel, and its deletion (clusters:operate). */
export function PodActions({ clusterId, row, canOperate, canExec }: Props) {
  const t = useTranslations("clusters");
  const common = useTranslations("common");
  const api = useClustersApi();
  const qc = useQueryClient();
  const logs = useLogsPanel();
  const [open, setOpen] = useState<"delete" | null>(null);
  const pod = {
    clusterId,
    namespace: row.namespace ?? "default",
    name: row.name,
    containers: (row.fields.containers as string[] | undefined) ?? [],
  };
  const showLogs = () => logs?.show({ name: row.name, pod });
  const showConsole = () => logs?.show({ name: row.name, pod, console: true });
  const del = useMutation({
    mutationFn: () => api.deletePod(clusterId, row.namespace ?? "default", row.name),
    onSuccess: () => {
      setOpen(null);
      void qc.invalidateQueries({ queryKey: ["cluster"] });
    },
  });
  return (
    <span className="flex items-center justify-end gap-2">
      <Button aria-controls="logs-panel" onClick={showLogs} size="sm" variant="outline">{t("logs")}</Button>
      {canExec ? <Button aria-controls="logs-panel" onClick={showConsole} size="sm" variant="outline">{t("console.open")}</Button> : null}
      {canOperate ? <Button onClick={() => setOpen("delete")} size="sm" variant="ghost">{t("deletePod")}</Button> : null}
      <ConfirmDialog
        cancelLabel={common("cancel")}
        confirmLabel={t("deletePod")}
        onCancel={() => setOpen(null)}
        onConfirm={() => del.mutate()}
        open={open === "delete"}
        pending={del.isPending}
        title={t("deletePodTitle", { name: row.name })}
      >
        {t("deletePodBody")}
        {del.error ? <p className="pt-2 text-destructive" role="alert">{del.error.message}</p> : null}
      </ConfirmDialog>
    </span>
  );
}
