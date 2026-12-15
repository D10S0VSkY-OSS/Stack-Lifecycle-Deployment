"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Kpis } from "@/features/overview/ui/kpis";
import { useCloudView } from "@/features/workspaces/lib/use-cloud-view";
import { useDeployments } from "../lib/use-deployments";
import { ProviderTabs } from "./provider-tabs";
import { ViewChoice } from "./view-choice";

/** The provider tab in the URL (`?cloud=aws`), so a tab can be shared. */
export function useCloudTab() {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const select = (cloud: string) => {
    const next = new URLSearchParams(params);
    if (cloud) next.set("cloud", cloud);
    else next.delete("cloud");
    router.replace(next.size ? `${pathname}?${next}` : pathname, { scroll: false });
  };
  return { cloud: params.get("cloud") ?? "", select };
}

/** My view choice, the provider tabs (per-provider view, or a shared `?cloud=` link) and
 * the numbers of the chosen tab: the head of the deployments page and of the overview. */
export function CloudScope() {
  const { view } = useCloudView();
  const { cloud, select } = useCloudTab();
  const deploys = useDeployments().data ?? [];
  const tabbed = view === "per_provider" || Boolean(cloud);
  return (
    <>
      <ViewChoice />
      {tabbed && <ProviderTabs active={cloud} deploys={deploys} onSelect={select} />}
      <Kpis cloud={cloud} />
    </>
  );
}
