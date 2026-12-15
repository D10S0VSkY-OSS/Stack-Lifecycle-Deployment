"use client";

import { useRouter } from "next/navigation";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { useTranslations } from "@/lib/i18n-client";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { deployApi } from "../lib/api";
import { deployRuns } from "../lib/runs-api";
import type { DeployAction } from "../lib/use-deploy-action";
import type { Confirmable } from "./deploy-actions";

// Destroy and delete queue through v2 (an Idempotency-Key per confirmation); delete
// destroys first, as v1 did, and force delete forgets the record only.
const runOf = (ws: string): Record<Confirmable, (id: string) => Promise<unknown>> => ({
  destroy: (id) => deployRuns(ws).run(id, "destroys"),
  delete: (id) => deployApi(ws).remove(id),
  forceDelete: (id) => deployApi(ws).forceRemove(id),
});

/** Confirmation for destroy, delete and force delete; deletes go back to the list. */
export function DeployConfirm({
  id,
  name,
  kind,
  action,
  onClose,
}: {
  id: string;
  /** Typed back by the user before anything runs. */
  name: string;
  kind: Confirmable | null;
  action: DeployAction;
  onClose: () => void;
}) {
  const t = useTranslations("deploys");
  const common = useTranslations("common");
  const router = useRouter();
  const RUN = runOf(useWorkspaces().current?.slug ?? "");
  const confirm = () => {
    if (!kind) return;
    const then = kind === "destroy" ? onClose : () => router.push("/deploys");
    action.run(kind, () => RUN[kind](id), then);
  };
  return (
    <ConfirmDialog
      cancelLabel={common("cancel")}
      confirmLabel={kind ? t(`actions.${kind}`) : ""}
      onCancel={onClose}
      onConfirm={confirm}
      open={kind !== null}
      pending={action.pending !== null}
      title={kind ? t(`confirm.${kind}`) : ""}
      typeToConfirm={{ text: name, label: t("confirm.typeName", { name }) }}
    >
      <p>{kind ? t(`confirm.${kind}Body`) : ""}</p>
      {kind === "destroy" ? null : <p className="text-muted-foreground">{common("irreversible")}</p>}
    </ConfirmDialog>
  );
}
