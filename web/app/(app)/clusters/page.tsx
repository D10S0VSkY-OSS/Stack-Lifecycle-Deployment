"use client";

import Link from "next/link";
import { useId, useState } from "react";
import { Label, Select } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { useClusters } from "@/features/clusters/lib/use-clusters";
import { ClusterView } from "@/features/clusters/ui/cluster-view";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useTranslations } from "@/lib/i18n-client";

const whole = (permission: string) => ({ permission, workspace: true });
const PROVIDERS = "/providers?tab=kubernetes";

/** The workspace's Kubernetes accounts (Providers), browsed and operated here. */
export default function ClustersPage() {
  const t = useTranslations("clusters");
  const can = usePermissions();
  const pickId = useId();
  const { data, isLoading } = useClusters();
  const [picked, setPicked] = useState("");
  const current = data?.find((c) => c.id === picked) ?? data?.[0];
  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <BrandSpinner size={40} />
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
        <span className="flex items-center gap-3">
          {current ? (
            <>
              <Label htmlFor={pickId}>{t("pick")}</Label>
              <Select id={pickId} onChange={(e) => setPicked(e.target.value)} value={current.id}>
                {data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </Select>
            </>
          ) : null}
          <Link className="whitespace-nowrap text-sm underline underline-offset-4" href={PROVIDERS}>
            {current ? t("manageInProviders") : t("addInProviders")}
          </Link>
        </span>
      </div>
      {current ? (
        <ClusterView
          canApply={can(whole("clusters:apply")) && can(whole("cloud-accounts:use"))}
          canOperate={can(whole("clusters:operate")) && can(whole("cloud-accounts:use"))}
          clusterId={current.id}
          key={current.id}
        />
      ) : (
        <p className="text-sm text-muted-foreground">{t("empty")}</p>
      )}
    </div>
  );
}
