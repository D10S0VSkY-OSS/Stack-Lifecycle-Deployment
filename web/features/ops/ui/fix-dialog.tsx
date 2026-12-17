"use client";

import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { useTranslations } from "@/lib/i18n-client";
import { isFinal, type Rule } from "../lib/rules";
import { RunResources } from "./policy-runs";

/** The second step: what will change, whether it can be undone, and a yes. */
export function FixDialog(props: {
  rule: Rule;
  account: string;
  open: boolean;
  pending: boolean;
  error?: string;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const t = useTranslations("rules");
  const common = useTranslations("common");
  const { template, policy } = props.rule;
  const run = policy?.last_run;
  if (!run || !template.fix) return null;
  const final = isFinal(template.fix);
  const shown = run.summary?.resources?.length ?? 0;
  const total = run.matched_count ?? shown;
  return (
    <ConfirmDialog
      cancelLabel={common("cancel")}
      confirmLabel={t("dialog.confirm")}
      onCancel={props.onCancel}
      onConfirm={props.onConfirm}
      open={props.open}
      pending={props.pending}
      title={t("dialog.title", { rule: t(`titles.${template.key}`) })}
      typeToConfirm={final ? { text: props.account, label: t("dialog.type", { account: props.account }) } : undefined}
    >
      <div className="flex flex-col gap-3">
        <p>
          {t(`fixes.${template.fix.replaceAll("-", "_")}`)} <strong>{t(final ? "dialog.noUndo" : "dialog.undo")}</strong>
        </p>
        <p>{t("dialog.found")}</p>
        <div className="max-h-60 overflow-auto"><RunResources run={run} /></div>
        {shown < total ? <p className="text-muted-foreground">{t("resourceNote", { shown, total })}</p> : null}
        <p>{t("dialog.daily")}</p>
        {props.error ? <p className="text-destructive" role="alert">{props.error}</p> : null}
      </div>
    </ConfirmDialog>
  );
}
