"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Badge, Button } from "@sld/ui";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { useTranslations } from "@/lib/i18n-client";
import type { Integration } from "../types";
import { useIntegrationsApi } from "../lib/use-integrations";

/** Row actions: connection test, edit and delete (behind a confirmation). */
export function IntegrationActions({ integration, onEdit }: { integration: Integration; onEdit: () => void }) {
  const t = useTranslations("admin.integrations");
  const common = useTranslations("common");
  const qc = useQueryClient();
  const [confirming, setConfirming] = useState(false);
  const api = useIntegrationsApi();
  const test = useMutation({ mutationFn: () => api.check(integration.id) });
  const del = useMutation({
    mutationFn: () => api.remove(integration.id),
    onSuccess: () => {
      setConfirming(false);
      void qc.invalidateQueries({ queryKey: ["integrations"] });
    },
  });
  // The detail names the token's permissions, so a read-only one shows before saving fails.
  const passed = test.data?.ok === true;
  const result = test.error?.message ?? (test.data ? (test.data.detail ?? (passed ? "ok" : t("failed"))) : null);
  return (
    <span className="flex items-center justify-end gap-2">
      {result ? <Badge role="status" variant={passed ? "default" : "destructive"}>{result}</Badge> : null}
      <Button disabled={test.isPending} onClick={() => test.mutate()} size="sm" variant="outline">
        {test.isPending ? t("testing") : t("test")}
      </Button>
      <Button onClick={onEdit} size="sm" variant="outline">{common("edit")}</Button>
      <Button onClick={() => setConfirming(true)} size="sm" variant="ghost">{common("delete")}</Button>
      <ConfirmDialog
        cancelLabel={common("cancel")}
        confirmLabel={common("delete")}
        onCancel={() => setConfirming(false)}
        onConfirm={() => del.mutate()}
        open={confirming}
        pending={del.isPending}
        title={t("deleteTitle", { name: integration.name })}
      >
        {t("deleteBody")} {common("irreversible")}
        {del.error ? <p className="pt-2 text-destructive" role="alert">{del.error.message}</p> : null}
      </ConfirmDialog>
    </span>
  );
}
