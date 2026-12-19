"use client";

import { useDeployment } from "@/features/deployments/lib/use-deployments";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useEffect, useState } from "react";
import { Badge, Card } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { useDeployLog } from "@/features/deploy-logs/lib/use-deploy-log";
import type { Deployment } from "@/lib/sld";
import { useTranslations } from "@/lib/i18n-client";
import { EngineBadge } from "@sld/ui/engine-badge";
import { engineOf } from "../lib/kinds";
import { StackLabel } from "@/features/stacks/ui/stack-icon-by-name";
import { useDeployAction } from "../lib/use-deploy-action";
import { DeployActions, type Confirmable, type Panel } from "./deploy-actions";
import { DeployConfirm } from "./deploy-confirm";
import { DeployEditForm } from "./deploy-edit-form";
import { DeployGuards } from "./deploy-guards";
import { PowerBadge, PowerControls } from "./power-controls";
import { PolicyDecisionCard } from "./policy-decision";
import { FollowedTerminal, GeneratedPanel, OutputsPanel, ResourcesPanel, Section } from "./deploy-panels";
import { TASK_LOG_ID, usePanelParam } from "./use-panel-param";

/** What the assistant gets about the deployment on screen: no variables (secrets). */
const DETAIL_FIELDS = [
  "id", "name", "stack_name", "stack_branch", "environment", "squad",
  "action", "username", "task_id", "updated_at", "drift", "protected", "power_status",
];

/** One deployment: actions, guards, optional panels and the live task log. */
export function DeployDetail({ id }: { id: string }) {
  const t = useTranslations("deploys");
  const can = usePermissions();
  const [panel, setPanel] = useState<Panel | null>(null);
  const [confirming, setConfirming] = useState<Confirmable | null>(null);
  const action = useDeployAction(id);
  const deploy = useDeployment(id, true, 10_000);
  const { state, running, log } = useDeployLog(deploy.data?.task_id);
  const { refetch } = deploy;
  useEffect(() => {
    if (state === "FAILURE") void refetch(); // a plan-gate refusal lands on the row
  }, [state, refetch]);
  usePanelParam(setPanel, Boolean(deploy.data));

  if (deploy.isLoading) {
    return <div className="flex h-64 items-center justify-center"><BrandSpinner size={40} /></div>;
  }
  const d = deploy.data;
  if (!d) return <p className="text-muted-foreground">{t("notFound")}</p>;
  const toggle = (p: Panel) => setPanel((current) => (current === p ? null : p));

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-xl font-bold text-foreground">{d.name}</h1>
        <EngineBadge engine={engineOf(d)} />
        <Badge variant={state === "SUCCESS" ? "default" : running ? "secondary" : "destructive"}>{state ?? "…"}</Badge>
        <PowerBadge deploy={d} />
        {running ? <BrandSpinner size={20} /> : null}
        <DeployActions action={action} confirm={setConfirming} deploy={d} running={running} togglePanel={toggle} />
        {can({ permission: "deployments:power" }) ? (
          <PowerControls action={action} busy={running || action.pending !== null} deploy={d} />
        ) : null}
      </div>
      {action.error ? <p className="text-sm text-destructive" role="alert">{action.error.message}</p> : null}
      <DeploySummary deploy={d} />
      <PolicyDecisionCard deploy={d} />
      <DeployGuards action={action} deploy={d} />
      {panel === "edit" ? <DeployEditForm action={action} deploy={d} key={d.id} onDone={() => setPanel(null)} /> : null}
      {panel === "outputs" ? <OutputsPanel id={id} /> : null}
      {panel === "resources" ? <ResourcesPanel id={id} /> : null}
      {panel === "generated" ? <GeneratedPanel taskId={d.task_id} /> : null}
      <div id={TASK_LOG_ID} className="scroll-mt-4">
        <Section title={`${t("sections.log")} ${running ? t("sections.updating") : ""}`}>
          <FollowedTerminal copy={log}>{log || t("sections.emptyLog")}</FollowedTerminal>
        </Section>
      </div>
      <DeployConfirm action={action} id={id} kind={confirming} name={d.name} onClose={() => setConfirming(null)} />
    </div>
  );
}

function DeploySummary({ deploy: d }: { deploy: Deployment }) {
  const t = useTranslations("deploys.summary");
  const cells: [string, React.ReactNode][] = [
    [t("stack"), <StackLabel key="stack" name={d.stack_name} />],
    [t("branch"), d.stack_branch],
    [t("environment"), `${d.environment} · ${d.squad}`],
    [t("by"), d.username],
  ];
  return (
    <Card className="grid grid-cols-2 gap-x-8 gap-y-2 p-5 text-sm lg:grid-cols-4">
      {cells.map(([label, value]) => (
        <div key={label}><span className="text-muted-foreground">{label}</span><br />{value}</div>
      ))}
    </Card>
  );
}
