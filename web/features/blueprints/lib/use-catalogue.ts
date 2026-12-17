"use client";

import { useRouter } from "next/navigation";
import { useCreateApp, useCreateStack, useStacks } from "@/features/stacks/lib/queries";
import { availableTemplates } from "@/features/workflows/lib/templates";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { isPathKey } from "@/lib/path-id";
import { APP_IDS, APPS } from "./apps";
import type { Blueprint } from "./catalogue";
import { STARTER_IDS, STARTERS, starterStack, type StarterId } from "./starters";

export const deployHref = (stack: string) => `/deploys/new?stack=${encodeURIComponent(stack)}`;

/** Everything the person may choose: the workspace's stacks, the starters it has not added
 *  yet (only for who may add one and deploy it) and the workflow templates. */
export function useCatalogue() {
  const t = useTranslations("blueprints");
  const workflows = useTranslations("workflowList.templateCards");
  const can = usePermissions();
  const ready = Boolean(useWorkspaces().current);
  const { data, isLoading, error } = useStacks();
  const stacks = data ?? [];
  const taken = new Set(stacks.map((s) => s.stack_name));
  const adds = can({ permission: "stacks:write" }) && can({ permission: "deployments:write" });

  const team = stacks.map((s): Blueprint => ({
    ...s,
    source: "team",
    name: s.stack_name,
    title: s.stack_name,
    href: isPathKey(s.stack_name) ? `/blueprints/${s.stack_name}` : `/stacks/${String(s.id)}`,
  }));
  const starters = STARTER_IDS.filter((id) => adds && !taken.has(id)).map((id): Blueprint => ({
    ...STARTERS[id],
    source: "starter",
    name: id,
    title: t(`starters.${id}.name`),
    description: t(`starters.${id}.text`),
    href: `/blueprints/${id}`,
  }));
  const apps = APP_IDS.filter(() => adds && can({ permission: "integrations:read" })).map((id): Blueprint => ({
    source: "app",
    name: id,
    title: t(`apps.${id}.name`),
    description: t(`apps.${id}.text`),
    href: `/blueprints/${id}`,
    icon: "gcp",
    iac_type: "terraform",
    mark: APPS[id],
  }));
  const templates = can({ permission: "workflows:write" }) ? availableTemplates([...taken]) : [];
  const flows = templates.map((id): Blueprint => ({
    source: "workflow",
    name: id,
    title: workflows(`${id}.name`),
    description: workflows(`${id}.text`),
    href: `/workflows/new?template=${id}`,
    template: id,
  }));
  return { items: [...apps, ...team, ...starters, ...flows], stacks, isLoading: isLoading || !ready, error };
}

/** Registers a starter as a stack, then opens its deployment form. */
export function useStarter() {
  const router = useRouter();
  const create = useCreateStack(() => undefined);
  const add = (id: StarterId, description: string) =>
    create.mutate(starterStack(id, description), { onSuccess: () => router.push(deployHref(id)) });
  return { add, adding: create.isPending || create.isSuccess, error: create.error };
}

/** Creates an application's repository and its stack, then opens the stack's deployment form. */
export function useNewApp() {
  const router = useRouter();
  const create = useCreateApp((stack) => router.push(deployHref(stack)));
  return { create: create.mutate, creating: create.isPending || create.isSuccess, error: create.error };
}
