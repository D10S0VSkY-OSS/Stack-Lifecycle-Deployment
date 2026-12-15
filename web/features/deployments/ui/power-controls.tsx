"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Badge, Button } from "@sld/ui";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import type { Deployment } from "@/lib/sld";
import { deployRuns, type PowerPlan } from "../lib/runs-api";
import type { DeployAction } from "../lib/use-deploy-action";

type Power = "power-offs" | "power-ons";
const VARIANT = { on: "success", off: "warning", partial: "warning", unknown: "secondary" } as const;

/** The power status of a deployment, with the drift note as its tooltip. */
export function PowerBadge({ deploy }: { deploy: Deployment }) {
  const t = useTranslations("deploys.power");
  const status = deploy.power_status;
  if (!status) return null;
  return <Badge title={t("driftHint")} variant={VARIANT[status]}>{t(`status.${status}`)}</Badge>;
}

function PlanList({ plan, off }: { plan: PowerPlan | undefined; off: boolean }) {
  const t = useTranslations("deploys.power");
  if (!plan) return <p className="text-muted-foreground">{t("loading")}</p>;
  const touched = plan.resources.filter((r) => r.effect !== "unsupported");
  const skipped = plan.resources.length - touched.length;
  return (
    <>
      {touched.length ? (
        <ul className="my-2 flex max-h-60 flex-col gap-1 overflow-auto">
          {touched.map((r) => (
            <li className="flex justify-between gap-3" key={r.address}>
              <code className="text-xs">{r.address}</code>
              <span className="text-xs text-muted-foreground">{t(`effects.${off ? "off" : "on"}.${r.effect}`)}</span>
            </li>
          ))}
        </ul>
      ) : <p className="my-2">{t("nothing")}</p>}
      {skipped ? <p className="text-xs text-muted-foreground">{t("unsupported", { count: skipped })}</p> : null}
    </>
  );
}

const powerable = (plan: PowerPlan | undefined) => Boolean(plan?.resources.some((r) => r.effect !== "unsupported"));

/** "Apagar" / "Encender": each asks first, listing what the power plan would touch. Hidden
 *  when the state holds nothing that can be powered (today: AWS compute and databases). */
export function PowerControls({ deploy: d, action, busy }: { deploy: Deployment; action: DeployAction; busy: boolean }) {
  const t = useTranslations("deploys.power");
  const common = useTranslations("common");
  const runs = deployRuns(useWorkspaces().current?.slug ?? "");
  const id = String(d.id);
  const [asking, setAsking] = useState<Power | null>(null);
  const plan = useQuery({ queryKey: ["power-plan", id], queryFn: () => runs.powerPlan(id) });
  const off = asking === "power-offs";
  const confirm = () => {
    if (asking) action.run(asking, () => runs.run(id, asking), () => setAsking(null));
  };
  if (!powerable(plan.data)) return null;
  return (
    <>
      <Button disabled={busy} onClick={() => setAsking("power-offs")} variant="outline">{t("off")}</Button>
      <Button disabled={busy} onClick={() => setAsking("power-ons")} variant="outline">{t("on")}</Button>
      <ConfirmDialog
        cancelLabel={common("cancel")}
        confirmLabel={off ? t("off") : t("on")}
        onCancel={() => setAsking(null)}
        onConfirm={confirm}
        open={asking !== null}
        pending={action.pending !== null}
        title={t(off ? "offTitle" : "onTitle", { name: d.name })}
      >
        <p>{off ? t("offBody") : t("onBody")}</p>
        <PlanList off={off} plan={plan.data} />
        {off ? <p className="mt-2 text-xs text-muted-foreground">{t("driftHint")}</p> : null}
      </ConfirmDialog>
    </>
  );
}
