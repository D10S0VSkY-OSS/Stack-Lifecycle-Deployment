"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Label, Switch } from "@sld/ui";
import { DAILY } from "@/features/ops/lib/rules";
import { schedulesApi } from "@/features/ops/lib/schedules-v2";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useTranslations } from "@/lib/i18n-client";

/** Repeats the scan of one account (`provider:bindingId`) every day. */
export function DailyScan({ ws, target }: { ws: string; target: string }) {
  const t = useTranslations("rules");
  const qc = useQueryClient();
  const api = schedulesApi(ws);
  const [provider, id] = target.split(":");
  const kind = provider === "aws" ? "scan_account" : `scan_${provider}`;
  const { data } = useQuery({ queryKey: ["schedules", ws], queryFn: () => api.list(), enabled: Boolean(ws) });
  const found = data?.find((s) => s.target_kind === kind && s.target_id === id);
  const toggle = useMutation({
    mutationFn: (on: boolean) =>
      found
        ? api.change(found.id, { enabled: on })
        : api.create({ action: "security_scan", cron: DAILY, timezone: "UTC", provider, account_id: Number(id) }),
    onSettled: () => qc.invalidateQueries({ queryKey: ["schedules"] }),
  });
  // The schedule of an account reaches the whole workspace, as the scan's results do.
  if (!usePermissions()({ permission: "schedules:write", workspace: true })) return null;
  return (
    <div className="flex items-center gap-2">
      <Switch
        checked={found?.enabled ?? false}
        disabled={!data || toggle.isPending}
        id="sc-daily"
        onCheckedChange={(on) => toggle.mutate(on)}
      />
      <Label htmlFor="sc-daily">{t("daily")}</Label>
      {toggle.error ? <span className="text-sm text-destructive" role="alert">{toggle.error.message}</span> : null}
    </div>
  );
}
