"use client";

import { useRouter } from "next/navigation";
import { Button, type ButtonVariant } from "@sld/ui";
import type { Deployment } from "@/lib/sld";
import { useTranslations } from "@/lib/i18n-client";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useDeployApi } from "../lib/use-deploy-api";
import { deployRuns } from "../lib/runs-api";
import type { DeployAction } from "../lib/use-deploy-action";

export type Panel = "edit" | "outputs" | "resources" | "generated";
export type Confirmable = "destroy" | "delete" | "forceDelete";
// sld-worker CONTRACT.md: Ansible has no inverse and no drift (its delete only forgets
// the record); Helm and Kustomize destroy but have no drift.
const NOT_OFFERED: Record<string, ReadonlySet<string>> = {
  ansible: new Set(["drift", "destroy", "delete"]),
  helm: new Set(["drift"]),
  kustomize: new Set(["drift"]),
};

export const offeredFor = (engine: string | undefined, key: string) => !NOT_OFFERED[engine ?? ""]?.has(key);

type Def = {
  key: string;
  /** The deployments permission its route asks; none: a read. Hidden without it. */
  needs?: string;
  variant: ButtonVariant;
  onClick: () => void;
  disabled?: boolean;
  hint?: string;
};

/** Every action button of a deployment, as one table (Flask deploy-stream actions). */
export function DeployActions(props: {
  deploy: Deployment;
  running: boolean;
  action: DeployAction;
  togglePanel: (panel: Panel) => void;
  confirm: (kind: Confirmable) => void;
}) {
  const t = useTranslations("deploys");
  const router = useRouter();
  const { deploy: d, running, action, togglePanel, confirm } = props;
  const id = String(d.id);
  const runs = deployRuns(useWorkspaces().current?.slug ?? "");
  const deployApi = useDeployApi();
  const busy = running || action.pending !== null;
  const locked = running || Boolean(d.protected);
  const run = (key: string, fn: () => Promise<unknown>): Def["onClick"] => () => action.run(key, fn);
  const can = usePermissions();
  const defs: Def[] = [
    { key: "plan", needs: "plan", variant: "outline", disabled: busy, onClick: run("plan", () => runs.run(id, "plans")) },
    { key: "redeploy", needs: "apply", variant: "outline", disabled: busy, onClick: run("redeploy", () => runs.run(id, "applies")) },
    { key: "edit", needs: "write", variant: "outline", disabled: running, onClick: () => togglePanel("edit") },
    { key: "drift", needs: "plan", variant: "outline", disabled: busy, onClick: run("drift", () => runs.run(id, "drifts")) },
    { key: "outputs", variant: "ghost", onClick: () => togglePanel("outputs") },
    { key: "resources", variant: "ghost", onClick: () => togglePanel("resources") },
    { key: "generated", variant: "ghost", onClick: () => togglePanel("generated") },
    { key: "unlock", needs: "write", variant: "ghost", hint: t("actions.unlockHint"), onClick: run("unlock", () => deployApi.unlock(id)) },
    { key: "lock", needs: "write", variant: "ghost", hint: t("actions.lockHint"), onClick: run("lock", () => deployApi.lock(id)) },
    { key: "dropTask", needs: "write", variant: "ghost", hint: t("actions.dropTaskHint"), disabled: !d.task_id, onClick: run("dropTask", () => deployApi.dropTask(d.task_id)) },
    { key: "clone", needs: "write", variant: "outline", onClick: () => router.push(`/deploys/new?from=${id}`) },
    { key: "destroy", needs: "destroy", variant: "outline", disabled: locked, onClick: () => confirm("destroy") },
    { key: "delete", needs: "destroy", variant: "ghost", disabled: locked, onClick: () => confirm("delete") },
    { key: "forceDelete", needs: "destroy", variant: "ghost", disabled: locked, onClick: () => confirm("forceDelete") },
  ];
  return (
    <div className="ml-auto flex flex-wrap items-center gap-2">
      {defs.filter((def) => offeredFor(d.engine, def.key) && (!def.needs || can({ permission: `deployments:${def.needs}` }))).map((def) => (
        <Button data-assistant-target={def.key} disabled={def.disabled} key={def.key} onClick={def.onClick} size="sm" title={def.hint} variant={def.variant}>
          {action.pending === def.key ? t("queued") : t(`actions.${def.key}`)}
        </Button>
      ))}
    </div>
  );
}
