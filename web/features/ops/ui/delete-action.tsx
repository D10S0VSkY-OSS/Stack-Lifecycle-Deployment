"use client";

import { useMutation, useQueryClient, type QueryKey } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "@sld/ui";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { sld } from "@/lib/sld";
import { useTranslations } from "@/lib/i18n-client";

/** "Borrar" button that DELETEs `path` after a confirmation dialog. */
export function DeleteAction({
  path,
  invalidate,
  title,
  body,
}: {
  path: string;
  invalidate: QueryKey[];
  title: string;
  body: string;
}) {
  const t = useTranslations("common");
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const del = useMutation({
    mutationFn: () => sld(path, { method: "DELETE" }),
    onSuccess: () => {
      setOpen(false);
      for (const queryKey of invalidate) void qc.invalidateQueries({ queryKey });
    },
  });
  return (
    <>
      <Button onClick={() => setOpen(true)} size="sm" variant="ghost">
        {t("delete")}
      </Button>
      <ConfirmDialog
        cancelLabel={t("cancel")}
        confirmLabel={t("delete")}
        onCancel={() => setOpen(false)}
        onConfirm={() => del.mutate()}
        open={open}
        pending={del.isPending}
        title={title}
      >
        <p>{body}</p>
        <p className="text-muted-foreground">{t("irreversible")}</p>
        {del.isError ? <p className="text-destructive">{del.error.message}</p> : null}
      </ConfirmDialog>
    </>
  );
}
