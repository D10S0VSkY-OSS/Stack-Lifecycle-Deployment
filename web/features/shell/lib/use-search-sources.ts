"use client";

import { useQuery } from "@tanstack/react-query";
import { useCloudAccounts } from "@/features/cloud-accounts/lib/api";
import { useDeployments } from "@/features/deployments/lib/use-deployments";
import { useStacks } from "@/features/stacks/lib/queries";
import { WORKFLOWS_KEY } from "@/features/workflows/lib/queries";
import { useWorkflowsApi } from "@/features/workflows/lib/use-workflows-api";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { navLabel, type NavItem } from "../ui/breadcrumb";
import type { SearchSources } from "./search-results";

/**
 * What the global search looks through. `nav` is the sidebar's, already narrowed to what
 * the person may read, so it also gates the provider and workflow lists; a failed query
 * just adds nothing.
 */
export function useSearchSources(nav: readonly NavItem[]): SearchSources {
  const t = useTranslations("shell");
  const shows = (href: string) => nav.some((item) => item.href === href);
  const ws = useWorkspaces().current?.slug;
  const workflowsApi = useWorkflowsApi();
  const workflows = useQuery({
    queryKey: WORKFLOWS_KEY,
    queryFn: workflowsApi.list,
    enabled: Boolean(ws) && shows("/workflows"),
  });
  return {
    sections: nav.map((item) => ({
      title: navLabel(t, item.label),
      meta: t(`groups.${item.group}`),
      href: item.href,
    })),
    deployments: useDeployments(false).data ?? [],
    stacks: useStacks().data ?? [],
    providers: useCloudAccounts(shows("/providers") ? ws : undefined).data ?? [],
    workflows: workflows.data ?? [],
  };
}
