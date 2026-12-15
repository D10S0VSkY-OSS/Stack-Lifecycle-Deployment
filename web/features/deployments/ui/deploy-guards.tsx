"use client";

import { Badge, Button, Card, Switch } from "@sld/ui";
import type { Deployment } from "@/lib/sld";
import { useTranslations } from "@/lib/i18n-client";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { deployRuns } from "../lib/runs-api";
import type { DeployAction } from "../lib/use-deploy-action";

/** Protection and approval gate of a deployment. */
export function DeployGuards({ deploy: d, action }: { deploy: Deployment; action: DeployAction }) {
  const t = useTranslations("deploys.guards");
  const id = String(d.id);
  const runs = deployRuns(useWorkspaces().current?.slug ?? "");
  const busy = action.pending !== null;
  const approve = (value: boolean) => action.run("approve", () => runs.approve(id, value));
  return (
    <Card className="flex flex-wrap items-center gap-x-8 gap-y-3 p-5 text-sm">
      <span className="flex items-center gap-2">
        <Switch checked={Boolean(d.protected)} disabled={busy} id="g-protected"
          onCheckedChange={(v) => action.run("protect", () => runs.protect(id, v))} />
        <label htmlFor="g-protected">{t("protected")}</label>
      </span>
      <span className="flex items-center gap-2">
        <Switch checked={Boolean(d.requires_approval)} disabled={busy} id="g-approval"
          onCheckedChange={(v) => action.run("requireApproval", () => runs.requireApproval(id, v))} />
        <label htmlFor="g-approval">{t("requiresApproval")}</label>
      </span>
      {d.requires_approval && d.approved ? (
        <span className="flex items-center gap-2">
          <Badge>{d.approved_by ? t("approvedBy", { user: d.approved_by }) : t("approved")}</Badge>
          <Button disabled={busy} onClick={() => approve(false)} size="sm" variant="ghost">{t("revoke")}</Button>
        </span>
      ) : null}
      {d.requires_approval && !d.approved ? (
        <Button disabled={busy} onClick={() => approve(true)} size="sm">
          {action.pending === "approve" ? t("approving") : t("approve")}
        </Button>
      ) : null}
    </Card>
  );
}
