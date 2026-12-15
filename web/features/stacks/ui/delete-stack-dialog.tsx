"use client";

import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { useTranslations } from "@/lib/i18n-client";
import { useDeleteStack } from "../lib/queries";

/** Asks before deleting a stack; `name` null keeps it closed. */
export function DeleteStackDialog({ name, onClose, onDeleted }: {
  name: string | null;
  onClose: () => void;
  onDeleted?: () => void;
}) {
  const t = useTranslations("stacks");
  const common = useTranslations("common");
  const remove = useDeleteStack(() => {
    onClose();
    onDeleted?.();
  });
  return (
    <ConfirmDialog
      cancelLabel={common("cancel")}
      confirmLabel={common("delete")}
      onCancel={onClose}
      onConfirm={() => name && remove.mutate(name)}
      open={name !== null}
      pending={remove.isPending}
      title={t("deleteTitle", { name: name ?? "" })}
    >
      <p>{t("deleteBody")}</p>
      {remove.error ? <p className="mt-2 text-destructive" role="alert">{String(remove.error)}</p> : null}
    </ConfirmDialog>
  );
}
