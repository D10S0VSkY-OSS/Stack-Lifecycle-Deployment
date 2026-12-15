"use client";

import Link from "next/link";
import { Button } from "@sld/ui";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useTranslations } from "@/lib/i18n-client";
import { useIacScan, useUpdateStack } from "../lib/queries";
import { formFromStack, toPayload } from "../lib/stack-payload";
import type { StackRecord } from "../types";

const LINK = "sld-btn sld-btn-outline sld-btn-sm";

/** Toolbar of the stack details page. */
export function StackActions({ stack, onEdit, onDelete }: {
  stack: StackRecord;
  onEdit: () => void;
  onDelete: () => void;
}) {
  const t = useTranslations("stacks.actions");
  const common = useTranslations("common");
  const resync = useUpdateStack(() => undefined);
  const scan = useIacScan();
  const current = toPayload(formFromStack(stack));
  const error = resync.error ?? scan.error;
  const can = usePermissions();
  const deploys = can({ permission: "deployments:write" });
  const edits = can({ permission: "stacks:write" });
  return (
    <div className="flex flex-wrap items-center gap-2">
      {deploys ? (
        <>
          <Link className="sld-btn sld-btn-default sld-btn-sm" href={`/deploys/new?stack=${encodeURIComponent(stack.stack_name)}`}>
            {t("deploy")}
          </Link>
          <Link className={LINK} href={`/stacks/${String(stack.id)}/import-infra`}>{t("importInfra")}</Link>
        </>
      ) : null}
      {edits ? (
        <>
          <Button onClick={onEdit} size="sm" variant="outline">{common("edit")}</Button>
          <Button
            disabled={!current.ok || resync.isPending}
            onClick={() => current.ok && resync.mutate({ id: stack.id, payload: current.payload })}
            size="sm"
            variant="outline"
          >
            {resync.isPending ? t("resyncing") : t("resync")}
          </Button>
        </>
      ) : null}
      {can({ permission: "scans:run" }) ? (
        <Button disabled={scan.isPending} onClick={() => scan.mutate(stack.id)} size="sm" variant="outline">
          {scan.isPending ? t("scanning") : t("scan")}
        </Button>
      ) : null}
      <span aria-live="polite" className="text-sm text-muted-foreground">
        {resync.isSuccess ? t("resynced") : scan.isSuccess ? t("scanQueued") : ""}
      </span>
      {/* Destructive, so set apart at the end of the bar; the dialog still asks first. */}
      {edits ? <Button className="ml-auto" onClick={onDelete} size="sm" variant="destructive">{common("delete")}</Button> : null}
      {error ? <p className="w-full text-sm text-destructive" role="alert">{String(error)}</p> : null}
    </div>
  );
}
