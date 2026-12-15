"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, useSyncExternalStore } from "react";
import { Button, Card, Label, Select } from "@sld/ui";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { nextRuns } from "../lib/cron-next";
import { isValidCron } from "../lib/cron";
import { schedulesApi } from "../lib/schedules-v2";
import { ScheduleBuilder, type ScheduleWhen } from "./schedule-builder";
import { DeploymentPicker } from "./deployment-picker";
import { browserZone } from "./timezone-field";

const noop = () => () => {};
/** False on the server and while hydrating: the zone and "now" exist only in the browser. */
const useHydrated = () => useSyncExternalStore(noop, () => true, () => false);

export const DEPLOY_ACTIONS = ["power_off", "power_on", "plan", "drift", "apply", "destroy"] as const;

/** A new schedule: what to run, on which deployment, and when. */
export function ScheduleCreate() {
  const t = useTranslations("ops.schedules");
  const qc = useQueryClient();
  const api = schedulesApi(useWorkspaces().current?.slug ?? "");
  const [action, setAction] = useState<string>("power_off");
  const [deployId, setDeployId] = useState("");
  const [when, setWhen] = useState<ScheduleWhen>(() => ({ cron: "0 20 * * 1-5", timezone: browserZone() }));
  const create = useMutation({
    mutationFn: () => api.create({ action, ...when, deployment_id: Number(deployId) }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["schedules"] }),
  });
  const hydrated = useHydrated();
  const ready = deployId && isValidCron(when.cron) && nextRuns(when.cron, when.timezone, 1) !== null;
  return (
    <Card className="flex flex-col gap-4 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">{t("newTitle")}</h2>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="s-action">{t("action")}</Label>
          <Select id="s-action" onChange={(e) => setAction(e.target.value)} value={action}>
            {DEPLOY_ACTIONS.map((a) => <option key={a} value={a}>{t(`actions.${a}`)}</option>)}
          </Select>
          {action.startsWith("power") ? <span className="text-xs text-muted-foreground">{t("powerHint")}</span> : null}
        </div>
        <DeploymentPicker onChange={setDeployId} />
      </div>
      {hydrated ? <ScheduleBuilder onChange={setWhen} value={when} /> : null}
      <div className="flex flex-wrap items-center justify-end gap-3">
        {create.isError ? <p className="text-sm text-destructive" role="alert">{create.error.message}</p> : null}
        {create.isSuccess ? <p className="text-sm text-muted-foreground" role="status">{t("created")}</p> : null}
        <Button disabled={!ready || create.isPending} onClick={() => create.mutate()}>
          {create.isPending ? t("creating") : t("create")}
        </Button>
      </div>
    </Card>
  );
}
