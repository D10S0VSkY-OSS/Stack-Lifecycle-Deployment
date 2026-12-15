"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@sld/ui";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { useTranslations } from "@/lib/i18n-client";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { scansApi } from "../lib/scans-v2";

/** Deletes a scan result after confirmation. */
export function DeleteScanButton({ id, onDeleted }: { id: number; onDeleted?: () => void }) {
  const t = useTranslations("records.scans");
  const common = useTranslations("common");
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const ws = useWorkspaces().current?.slug ?? "";
  const del = useMutation({
    mutationFn: () => scansApi(ws).remove(id),
    onSuccess: () => {
      setOpen(false);
      void qc.invalidateQueries({ queryKey: ["scans"] });
      onDeleted?.();
    },
  });
  return (
    <>
      <Button onClick={() => setOpen(true)} size="sm" variant="ghost">{common("delete")}</Button>
      <ConfirmDialog
        cancelLabel={common("cancel")}
        confirmLabel={common("delete")}
        onCancel={() => setOpen(false)}
        onConfirm={() => del.mutate()}
        open={open}
        pending={del.isPending}
        title={t("deleteTitle")}
      >
        <p>{t("deleteText", { id })}</p>
        {del.error ? <p className="text-destructive" role="alert">{String(del.error)}</p> : null}
      </ConfirmDialog>
    </>
  );
}
