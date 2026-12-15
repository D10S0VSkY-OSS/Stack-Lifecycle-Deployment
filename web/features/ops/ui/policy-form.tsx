"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button, Card, Input, Label, Select, Textarea } from "@sld/ui";
import { useProjects } from "@/features/onboarding/lib/api";
import { pathKey } from "@/lib/path-id";
import { sldAll } from "@/lib/sld";
import { useTranslations } from "@/lib/i18n-client";
import { parseJsonObject } from "../lib/json-object";
import { defaultParams } from "../lib/policy";
import { useGovernance } from "../lib/use-governance";
import type { PolicyTemplateWithParams } from "../types";

type AccountBinding = { legacy_id: number; project_id: string | null };
type CloudAccount = { id: string; provider: string; name: string; bindings: AccountBinding[] };

type Mode = "detect" | "enforce";

function TemplateSelect({ templates, value, onPick }: {
  templates: PolicyTemplateWithParams[];
  value: string;
  onPick: (t: PolicyTemplateWithParams | undefined) => void;
}) {
  const copy = useTranslations("screens.forms");
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor="p-tpl">{copy("template")}</Label>
      <Select id="p-tpl" onChange={(e) => onPick(templates.find((x) => x.key === e.target.value))} value={value}>
        <option value="">{copy("pick")}</option>
        {templates.map((t) => (
          <option key={t.key} value={t.key}>[{t.section}] {t.name}</option>
        ))}
      </Select>
    </div>
  );
}

function ParamsField({ template, value, onChange }: {
  template?: PolicyTemplateWithParams;
  value: string;
  onChange: (v: string) => void;
}) {
  const t = useTranslations("ops.policies");
  const keys = Object.entries(template?.param_schema ?? {});
  const hint = keys.length
    ? t("paramsHint", { list: keys.map(([k, s]) => `${k} (${s.type ?? "?"})`).join(", ") })
    : t("noParams");
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor="p-params">{t("params")}</Label>
      <Textarea aria-describedby="p-params-hint" code id="p-params" onChange={(e) => onChange(e.target.value)} placeholder="{}" rows={3} value={value} />
      {template ? <p className="text-xs text-muted-foreground" id="p-params-hint">{hint}</p> : null}
    </div>
  );
}

/** The workspace's projects; an account bound to one fills it in. */
function ProjectSelect({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const tp = useTranslations("projectTerm");
  const copy = useTranslations("screens.forms");
  const { ws } = useGovernance();
  const projects = useProjects(ws).data ?? [];
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor="p-squad">{tp("label")}</Label>
      <Select id="p-squad" onChange={(e) => onChange(e.target.value)} value={value}>
        <option value="">{copy("pick")}</option>
        {projects.map((p) => (
          <option key={p.id} value={p.id}>{p.name}</option>
        ))}
      </Select>
    </div>
  );
}

/** The template provider's cloud accounts, one option per binding (the id policies run against). */
function AccountSelect({ provider, value, onChange }: {
  provider: string;
  value: string;
  onChange: (id: string, projectId: string | null) => void;
}) {
  const tp = useTranslations("projectTerm");
  const copy = useTranslations("screens.forms");
  const { ws } = useGovernance();
  const { data: accounts } = useQuery({
    queryKey: ["cloud-accounts", ws],
    queryFn: () => sldAll<CloudAccount>(`/api/v2/workspaces/${pathKey(ws)}/cloud-accounts`),
    enabled: Boolean(ws),
  });
  const data = (accounts ?? [])
    .filter((a) => a.provider === provider)
    .flatMap((a) => a.bindings.map((b) => ({ id: b.legacy_id, label: a.name, project: b.project_id })));
  const pick = (id: string) => onChange(id, data.find((a) => String(a.id) === id)?.project ?? null);
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor="p-acc">{copy("cloudAccount")}</Label>
      <Select id="p-acc" onChange={(e) => pick(e.target.value)} value={value}>
        <option value="">{tp("pickOrAll")}</option>
        {data.map((a) => (
          <option key={a.id} value={a.id}>{a.label} · #{String(a.id)}</option>
        ))}
      </Select>
    </div>
  );
}

function useCreatePolicy(onCreated: () => void) {
  const qc = useQueryClient();
  const { api } = useGovernance();
  return useMutation({
    mutationFn: (body: Record<string, unknown>) => api.create(body),
    onSuccess: () => {
      onCreated();
      void qc.invalidateQueries({ queryKey: ["policies"] });
    },
  });
}

/** Create a policy from a catalog template, with the template's params. */
export function PolicyForm({ templates }: { templates: PolicyTemplateWithParams[] }) {
  const t = useTranslations("ops.policies");
  const col = useTranslations("columns");
  const copy = useTranslations("screens.forms");
  const [template, setTemplate] = useState<PolicyTemplateWithParams>();
  const [f, setF] = useState({ name: "", squad: "", accountId: "", region: "", mode: "detect" as Mode, params: "" });
  const [paramsError, setParamsError] = useState(false);
  const set = (key: keyof typeof f) => (value: string) => setF((s) => ({ ...s, [key]: value }));
  // An account bound to one project decides it; one bound to all leaves the choice.
  const pickAccount = (accountId: string, projectId: string | null) =>
    setF((s) => ({ ...s, accountId, squad: projectId ?? s.squad }));
  const create = useCreatePolicy(() => setF((s) => ({ ...s, name: "" })));
  const pick = (tpl: PolicyTemplateWithParams | undefined) => {
    setTemplate(tpl);
    const defaults = defaultParams(tpl?.param_schema);
    setF((s) => ({
      ...s,
      name: s.name || (tpl?.key ?? ""),
      mode: tpl?.supports_enforce === false ? "detect" : s.mode,
      params: Object.keys(defaults).length ? JSON.stringify(defaults) : "",
    }));
  };
  const submit = () => {
    const params = parseJsonObject(f.params);
    setParamsError(params === null);
    if (params === null || !template) return;
    create.mutate({
      name: f.name, template_key: template.key, params, mode: f.mode,
      provider: template.provider, account_id: f.accountId ? Number(f.accountId) : null,
      region: f.region || null, squad: f.squad, enabled: true,
    });
  };
  return (
    <Card className="flex flex-col gap-3 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">{copy("newPolicy")}</h2>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <TemplateSelect onPick={pick} templates={templates} value={template?.key ?? ""} />
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="p-name">{col("name")}</Label>
          <Input id="p-name" onChange={(e) => set("name")(e.target.value)} value={f.name} />
        </div>
        <AccountSelect onChange={pickAccount} provider={template?.provider ?? "aws"} value={f.accountId} />
        <ProjectSelect onChange={set("squad")} value={f.squad} />
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="p-region">{copy("region")}</Label>
          <Input id="p-region" onChange={(e) => set("region")(e.target.value)} value={f.region} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="p-mode">{col("mode")}</Label>
          <Select id="p-mode" onChange={(e) => set("mode")(e.target.value)} value={f.mode}>
            <option value="detect">{copy("detect")}</option>
            <option disabled={template ? !template.supports_enforce : false} value="enforce">{copy("enforce")}</option>
          </Select>
        </div>
      </div>
      {template ? <p className="text-xs text-muted-foreground">{template.description}</p> : null}
      <ParamsField onChange={set("params")} template={template} value={f.params} />
      {paramsError ? <p className="text-sm text-destructive">{t("paramsInvalid")}</p> : null}
      <div>
        <Button disabled={!template || !f.name || !f.squad || create.isPending} onClick={submit}>{copy("createPolicy")}</Button>
      </div>
      {create.isError ? <p className="text-sm text-destructive">{create.error.message}</p> : null}
    </Card>
  );
}
