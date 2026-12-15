"use client";

import { HubTabs } from "@/features/shell/ui/hub-tabs";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { ListSearch, useListSearch } from "@/features/shell/ui/list-search";
import { schedulesApi } from "@/features/ops/lib/schedules-v2";
import { ScheduleCreate } from "@/features/ops/ui/schedule-create";
import { ScheduleTable } from "@/features/ops/ui/schedule-table";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import type { ScheduleV2 } from "@/lib/sld";

export default function SchedulesPage() {
  const t = useTranslations("ops.schedules");
  const qc = useQueryClient();
  const ws = useWorkspaces().current?.slug ?? "";
  const api = schedulesApi(ws);
  const { data, isLoading } = useQuery({
    queryKey: ["schedules", ws],
    queryFn: () => api.list(),
    enabled: Boolean(ws),
    refetchInterval: 15_000,
  });
  const toggle = useMutation({
    mutationFn: (s: ScheduleV2) => api.change(s.id, { enabled: !s.enabled }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["schedules"] }),
  });

  const can = usePermissions();
  const search = useListSearch(data ?? [], (s) =>
    [s.action, s.target_kind, s.target_id, s.cron, s.timezone, s.last_status].join(" "),
  );
  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
        <p className="text-sm text-muted-foreground">{t("intro")}</p>
      </div>
      <HubTabs active="schedules" hub="workflows" />
      {can({ permission: "schedules:write" }) ? <ScheduleCreate /> : null}
      {isLoading ? (
        <div className="flex h-32 items-center justify-center"><BrandSpinner size={32} /></div>
      ) : (
        <>
          <ListSearch {...search} />
          <ScheduleTable data={search.shown} onToggle={(s) => toggle.mutate(s)} />
        </>
      )}
      {toggle.isError ? <p className="text-sm text-destructive" role="alert">{toggle.error.message}</p> : null}
    </div>
  );
}
