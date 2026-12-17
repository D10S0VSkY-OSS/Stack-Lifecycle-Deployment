"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useState } from "react";
import { Button } from "@sld/ui";
import { schedulesApi } from "../lib/schedules-v2";
import { useGovernance } from "../lib/use-governance";
import { useTranslations } from "@/lib/i18n-client";
import type { Policy } from "../types";
import { CronAction } from "./cron-action";
import { DeleteAction } from "./delete-action";

/** Row actions of a policy: run now, schedule on a cron (v2 scheduler), delete. */
export function PolicyActions({ policy }: { policy: Policy }) {
  const t = useTranslations("ops.policies");
  const qc = useQueryClient();
  const [scheduled, setScheduled] = useState(false);
  const { ws, api } = useGovernance();
  const run = useMutation({
    mutationFn: () => api.run(policy.id),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["policy-runs", policy.id] });
      void qc.invalidateQueries({ queryKey: ["policies"] });
    },
  });
  // `custodian` is the scheduler's internal action key for policy runs.
  const schedule = (cron: string) =>
    schedulesApi(ws).create({ action: "custodian", cron, timezone: "UTC", policy_id: policy.id });
  const can = usePermissions();
  const writes = can({ permission: "governance:write" });
  return (
    <span className="flex items-start justify-end gap-2">
      {writes && <CronAction
        buttonLabel={scheduled ? t("scheduled") : t("schedule")}
        label={t("scheduleOf", { name: policy.name })}
        onDone={() => {
          setScheduled(true);
          void qc.invalidateQueries({ queryKey: ["schedules"] });
        }}
        submit={schedule}
      />}
      {can({ permission: "governance:run" }) && <Button disabled={run.isPending} onClick={() => run.mutate()} size="sm" variant="outline">
        {t("runNow")}
      </Button>}
      {writes && <DeleteAction
        body={t("deleteBody")}
        invalidate={[["policies"]]}
        path={api.path(policy.id)}
        title={t("deleteTitle", { name: policy.name })}
      />}
    </span>
  );
}
