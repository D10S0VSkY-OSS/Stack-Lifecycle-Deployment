"use client";

import Link from "next/link";
import { useState } from "react";
import { Badge, Button, Card } from "@sld/ui";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { useTranslations } from "@/lib/i18n-client";
import { FINISHED, RUN_VARIANT, type RunNode, type WorkflowRun } from "../types";
import { useRunActions } from "./use-run-actions";

function NodeChip({ node, onApprove, pending }: { node: RunNode; onApprove: () => void; pending: boolean }) {
  const t = useTranslations("workflows");
  return (
    <span className="flex items-center gap-2 rounded-md border border-border px-3 py-1.5 text-xs">
      <span className="font-mono">{node.name ?? node.key}</span>
      {node.needs.length ? <span className="text-muted-foreground">← {node.needs.join(", ")}</span> : null}
      <Badge variant={RUN_VARIANT[node.status] ?? "secondary"}>{t(`statuses.${node.status}`)}</Badge>
      {node.requires_approval && node.approved ? <Badge>{t("approved")}</Badge> : null}
      {node.status === "PENDING_APPROVAL" ? (
        <Button disabled={pending} onClick={onApprove} size="sm">{t("approve")}</Button>
      ) : null}
      {node.error ? <span className="text-destructive">{node.error}</span> : null}
    </span>
  );
}

type Actions = ReturnType<typeof useRunActions>;

function RunControls({ run, actions }: { run: WorkflowRun; actions: Actions }) {
  const t = useTranslations("workflows");
  const common = useTranslations("common");
  const { advance, approve, cancel } = actions;
  const [confirming, setConfirming] = useState(false);
  const gates = run.nodes.filter((n) => n.status === "PENDING_APPROVAL");
  // Approving goes through the gate's own endpoint (approver check included),
  // which advances the run on the server.
  const approveGates = async () => {
    for (const gate of gates) await approve.mutateAsync(gate.key).catch(() => undefined);
  };
  const busy = advance.isPending || approve.isPending;
  return (
    <span className="ml-auto flex gap-2">
      {gates.length ? (
        <Button disabled={busy} onClick={() => void approveGates()} size="sm" variant="primary">{t("approveAdvance")}</Button>
      ) : (
        <Button disabled={busy} onClick={() => advance.mutate()} size="sm" variant="outline">{t("advance")}</Button>
      )}
      <Button onClick={() => setConfirming(true)} size="sm" variant="ghost">{t("cancelRun")}</Button>
      <ConfirmDialog
        cancelLabel={common("cancel")}
        confirmLabel={t("cancelRun")}
        onCancel={() => setConfirming(false)}
        onConfirm={() => cancel.mutate(undefined, { onSettled: () => setConfirming(false) })}
        open={confirming}
        pending={cancel.isPending}
        title={t("cancelTitle")}
      >
        {t("cancelText")}
      </ConfirmDialog>
    </span>
  );
}

/** One run with its nodes; approve/advance/cancel while it is active. */
export function RunCard({ run, linked = true }: { run: WorkflowRun; linked?: boolean }) {
  const state = useTranslations("workflowList");
  const t = useTranslations("workflows");
  const actions = useRunActions(run.id);
  const { approve, error } = actions;
  return (
    <Card className="flex flex-col gap-3 p-4">
      <div className="flex flex-wrap items-center gap-2">
        {linked ? (
          <Link className="font-semibold text-primary no-underline hover:underline" href={`/workflows/runs/${String(run.id)}`}>
            {t("runTitle", { id: run.id })}
          </Link>
        ) : <span className="font-semibold">{t("runTitle", { id: run.id })}</span>}
        <Badge variant={RUN_VARIANT[run.status] ?? "secondary"}>{state(`statuses.${run.status}`)}</Badge>
        {run.action ? <Badge variant="secondary">{run.action}</Badge> : null}
        <span className="text-xs text-muted-foreground">{run.squad}</span>
        {FINISHED.includes(run.status) ? null : <RunControls actions={actions} run={run} />}
      </div>
      <div className="flex flex-wrap gap-2">
        {run.nodes.map((n) => (
          <NodeChip key={n.key} node={n} onApprove={() => approve.mutate(n.key)} pending={approve.isPending} />
        ))}
      </div>
      {error ? <p className="text-sm text-destructive" role="alert">{String(error)}</p> : null}
    </Card>
  );
}
