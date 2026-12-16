"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Badge, Button, Card, DataTable, Input, Label, Select, Switch } from "@sld/ui";
import { CopyText } from "@sld/ui/copy-text";
import { useDeployments } from "@/features/deployments/lib/use-deployments";
import { DeleteAction } from "@/features/ops/ui/delete-action";
import { DeploymentPicker } from "@/features/ops/ui/deployment-picker";
import { WORKFLOWS_KEY } from "@/features/workflows/lib/queries";
import { useWorkflowsApi } from "@/features/workflows/lib/use-workflows-api";
import { useTranslations } from "@/lib/i18n-client";
import { TRIGGERS_KEY, useChange, useWebhooksApi } from "../lib/use-webhooks";
import { ACTIONS, variableNames, type Trigger } from "../lib/webhooks-v2";
import { CallHistory } from "./history-dialog";
import { SecretOnce } from "./secret-once";

type Kind = Trigger["target_kind"];

const addressOf = (trigger: Trigger) => `${window.location.origin}${trigger.path}`;

function useWorkflowList() {
  return useQuery({ queryKey: WORKFLOWS_KEY, queryFn: useWorkflowsApi().list });
}

function WorkflowPicker({ value, onChange }: { value: string; onChange: (id: string) => void }) {
  const t = useTranslations("webhooks");
  const { data } = useWorkflowList();
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor="t-flow">{t("kinds.workflow")}</Label>
      <Select id="t-flow" onChange={(e) => onChange(e.target.value)} value={value}>
        <option value="">{t("in.chooseWorkflow")}</option>
        {(data ?? []).map((w) => <option key={w.id} value={String(w.id)}>{w.name}</option>)}
      </Select>
    </div>
  );
}

function NewTrigger() {
  const t = useTranslations("webhooks");
  const actions = useTranslations("ops.schedules.actions");
  const { api } = useWebhooksApi();
  const [form, setForm] = useState({ name: "", action: "plan", branch: "", variables: "" });
  const [kind, setKind] = useState<Kind>("deployment");
  const [target, setTarget] = useState("");
  const set = (key: keyof typeof form) => (value: string) => setForm((f) => ({ ...f, [key]: value }));
  const create = useChange(TRIGGERS_KEY, async () => {
    const made = await api.createTrigger({
      name: form.name,
      target_kind: kind,
      target_id: Number(target),
      action: form.action,
      branch: form.branch.trim() || null,
      variables: kind === "workflow" ? variableNames(form.variables) : [],
    });
    set("name")("");
    return made;
  });
  const choose = (next: Kind) => {
    setKind(next);
    setTarget("");
    if (!ACTIONS[next].includes(form.action)) set("action")("plan");
  };
  const text = (key: "name" | "branch" | "variables", label: string, hint?: string) => (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={`t-${key}`}>{label}</Label>
      <Input aria-describedby={hint ? `t-${key}-hint` : undefined} autoComplete="off" id={`t-${key}`} onChange={(e) => set(key)(e.target.value)} value={form[key]} />
      {hint ? <span className="text-xs text-muted-foreground" id={`t-${key}-hint`}>{hint}</span> : null}
    </div>
  );
  return (
    <Card className="flex flex-col gap-4 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">{t("in.new")}</h2>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {text("name", t("name"))}
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="t-kind">{t("in.target")}</Label>
          <Select id="t-kind" onChange={(e) => choose(e.target.value as Kind)} value={kind}>
            <option value="deployment">{t("kinds.deployment")}</option>
            <option value="workflow">{t("kinds.workflow")}</option>
          </Select>
        </div>
        {kind === "deployment" ? <DeploymentPicker onChange={setTarget} /> : <WorkflowPicker onChange={setTarget} value={target} />}
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="t-action">{t("in.action")}</Label>
          <Select id="t-action" onChange={(e) => set("action")(e.target.value)} value={form.action}>
            {ACTIONS[kind].map((a) => <option key={a} value={a}>{actions(a)}</option>)}
          </Select>
        </div>
        {text("branch", t("in.branch"), t("in.branchHint"))}
        {kind === "workflow" ? text("variables", t("in.variables"), t("in.variablesHint")) : null}
      </div>
      <p className="text-xs text-muted-foreground">{t("in.runsAsYou")}</p>
      <div className="flex flex-wrap items-center gap-3">
        <Button disabled={!form.name.trim() || !target || create.isPending} onClick={() => create.mutate(undefined)}>{t("create")}</Button>
        {create.error ? <p className="text-sm text-destructive" role="alert">{create.error.message}</p> : null}
      </div>
      {create.data ? <SecretOnce address={addressOf(create.data)} secret={create.data.secret} /> : null}
    </Card>
  );
}

function Target({ trigger }: { trigger: Trigger }) {
  const t = useTranslations("webhooks");
  const actions = useTranslations("ops.schedules.actions");
  const deployments = useDeployments(false).data ?? [];
  const workflows = useWorkflowList().data ?? [];
  const found = (trigger.target_kind === "deployment" ? deployments : workflows).find((x) => String(x.id) === trigger.target_id);
  return (
    <span className="flex flex-col items-start gap-1">
      <Badge variant={trigger.action === "destroy" ? "destructive" : "secondary"}>{actions(trigger.action)}</Badge>
      <span className="text-sm">{found?.name ?? `${t(`kinds.${trigger.target_kind}`)} ${trigger.target_id}`}</span>
      {trigger.branch ? <span className="font-mono text-xs text-muted-foreground">{trigger.branch}</span> : null}
    </span>
  );
}

/** Addresses other systems call to run an action here. */
export function Incoming() {
  const t = useTranslations("webhooks");
  const common = useTranslations("common");
  const { ws, api, canWrite } = useWebhooksApi();
  const { data, error } = useQuery({ queryKey: [TRIGGERS_KEY, ws], queryFn: api.triggers, enabled: Boolean(ws) });
  const toggle = useChange(TRIGGERS_KEY, api.toggleTrigger);
  const failed = error ?? toggle.error;
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-muted-foreground">{t("in.intro")}</p>
      {canWrite ? <NewTrigger /> : null}
      {failed ? <p className="text-sm text-destructive" role="alert">{failed.message}</p> : null}
      <DataTable<Trigger>
        columns={[
          { key: "name", header: t("name") },
          { key: "action", header: t("in.runs"), render: (x) => <Target trigger={x} /> },
          {
            key: "path", header: t("address"),
            render: (x) => (
              <CopyText copiedLabel={common("copied")} label={common("copy")} value={addressOf(x)}>
                <span className="font-mono text-xs text-muted-foreground">{`…/${x.path.slice(-12)}`}</span>
              </CopyText>
            ),
          },
          {
            key: "enabled", header: t("enabled"), align: "center",
            render: (x) => (
              <span className="relative">
                <label className="sr-only" htmlFor={`t-on-${x.id}`}>{t("enabledOf", { name: x.name })}</label>
                <Switch checked={x.enabled} disabled={!canWrite} id={`t-on-${x.id}`} onCheckedChange={() => toggle.mutate(x)} />
              </span>
            ),
          },
          {
            key: "id", header: "", align: "right",
            render: (x) => (
              <span className="flex items-center justify-end gap-2">
                <CallHistory id={x.id} name={x.name} />
                {canWrite ? (
                  <DeleteAction body={t("in.deleteBody")} invalidate={[[TRIGGERS_KEY]]} path={api.triggerPath(x.id)} title={t("deleteTitle", { name: x.name })} />
                ) : null}
              </span>
            ),
          },
        ]}
        data={data}
        emptyLabel={t("in.empty")}
        getRowKey={(x) => x.id}
        hoverable
      />
    </div>
  );
}
