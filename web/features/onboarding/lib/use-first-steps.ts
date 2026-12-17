"use client";

import { useIntegrations } from "@/features/admin/lib/use-integrations";
import { useCloudAccounts } from "@/features/cloud-accounts/lib/api";
import { useDeployments } from "@/features/deployments/lib/use-deployments";
import { useStacks } from "@/features/stacks/lib/queries";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useEnvironments, useProjects } from "./api";
import type { Done } from "./steps";

const GIT = new Set(["github", "gitlab"]);

/** What the workspace already has, read from the workspace itself; undefined while it loads. */
export function useFirstSteps(): Done | undefined {
  const ws = useWorkspaces().current?.slug;
  const projects = useProjects(ws);
  const environments = useEnvironments(ws);
  const integrations = useIntegrations();
  const accounts = useCloudAccounts(ws);
  const stacks = useStacks();
  const deployments = useDeployments(false);
  if ([projects, environments, integrations, accounts, stacks, deployments].some((q) => q.isPending)) return undefined;
  return {
    project: Boolean(projects.data?.length && environments.data?.length),
    git: Boolean(integrations.data?.some((i) => GIT.has(i.provider))),
    cloud: Boolean(accounts.data?.length),
    stack: Boolean(stacks.data?.length),
    deploy: Boolean(deployments.data?.length),
  };
}
