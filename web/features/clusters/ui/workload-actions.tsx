"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { Button, Input, Label } from "@sld/ui";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { useTranslations } from "@/lib/i18n-client";
import type { ResourceRow } from "../lib/api";
import { useClustersApi } from "../lib/use-clusters";

type Props = { clusterId: string; kind: string; row: ResourceRow };

/** Scale and rolling restart of a deployment or stateful set (clusters:operate). */
export function WorkloadActions({ clusterId, kind, row }: Props) {
  const t = useTranslations("clusters");
  const common = useTranslations("common");
  const api = useClustersApi();
  const qc = useQueryClient();
  const fieldId = useId();
  const [open, setOpen] = useState<"scale" | "restart" | null>(null);
  const [replicas, setReplicas] = useState(String(row.fields.replicas ?? 1));
  const ns = row.namespace ?? "default";
  const done = () => {
    setOpen(null);
    void qc.invalidateQueries({ queryKey: ["cluster"] });
  };
  const scale = useMutation({ mutationFn: () => api.scale(clusterId, ns, kind, row.name, Number(replicas)), onSuccess: done });
  const restart = useMutation({ mutationFn: () => api.restart(clusterId, ns, kind, row.name), onSuccess: done });
  const valid = /^\d{1,4}$/.test(replicas) && Number(replicas) <= 1000;
  return (
    <span className="flex items-center justify-end gap-2">
      <Button onClick={() => setOpen("scale")} size="sm" variant="outline">{t("scale")}</Button>
      <Button onClick={() => setOpen("restart")} size="sm" variant="ghost">{t("restart")}</Button>
      <ConfirmDialog
        cancelLabel={common("cancel")}
        confirmLabel={t("scale")}
        onCancel={() => setOpen(null)}
        onConfirm={() => valid && scale.mutate()}
        open={open === "scale"}
        pending={scale.isPending}
        title={t("scaleTitle", { name: row.name })}
      >
        <Label htmlFor={fieldId}>{t("replicas")}</Label>
        <Input id={fieldId} inputMode="numeric" max={1000} min={0} onChange={(e) => setReplicas(e.target.value)} type="number" value={replicas} />
        {scale.error ? <p className="pt-2 text-destructive" role="alert">{scale.error.message}</p> : null}
      </ConfirmDialog>
      <ConfirmDialog
        cancelLabel={common("cancel")}
        confirmLabel={t("restart")}
        onCancel={() => setOpen(null)}
        onConfirm={() => restart.mutate()}
        open={open === "restart"}
        pending={restart.isPending}
        title={t("restartTitle", { name: row.name })}
      >
        {t("restartBody")}
        {restart.error ? <p className="pt-2 text-destructive" role="alert">{restart.error.message}</p> : null}
      </ConfirmDialog>
    </span>
  );
}
