"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button, Card, Input, Label } from "@sld/ui";
import { Listbox } from "@sld/ui/listbox";
import { useTranslations } from "@/lib/i18n-client";
import { ALL, ProjectPicker } from "@/features/workspaces/ui/project-picker";
import { integrationSchema, splitList, type IntegrationForm } from "../lib/forms";
import { useIntegrationsApi } from "../lib/use-integrations";
import type { Integration } from "../types";
import { FormError } from "./form-error";
import { INTEGRATION_NAMES, IntegrationMark } from "./integration-mark";

const PROVIDERS = ["github", "gitlab", "jira", "monday", "grafana", "c3x", "agent"];
const EMPTY: IntegrationForm = { name: "", provider: "gitlab", base_url: "", username: "", token: "", squad: "*" };

const fromIntegration = (i: Integration): IntegrationForm => ({
  name: i.name, provider: i.provider, base_url: i.base_url ?? "",
  username: i.username ?? "", token: "", squad: i.squad.join(", "),
});

/** Create an integration, or edit every field of one (a blank token keeps the stored one). */
export function IntegrationFormCard({ integration, onDone }: { integration: Integration | null; onDone: () => void }) {
  const t = useTranslations("admin.integrations");
  const common = useTranslations("common");
  const qc = useQueryClient();
  const api = useIntegrationsApi();
  const [form, setForm] = useState(integration ? fromIntegration(integration) : EMPTY);
  const mutation = useMutation({
    mutationFn: (f: IntegrationForm) => api.save(integration, f),
    onSuccess: () => {
      setForm(EMPTY);
      void qc.invalidateQueries({ queryKey: ["integrations"] });
      onDone();
    },
  });
  const parsed = integrationSchema.safeParse(form);
  const ready = parsed.success && (Boolean(integration) || Boolean(form.token));
  const set = (key: keyof IntegrationForm) => (v: string) => setForm((f) => ({ ...f, [key]: v }));
  return (
    <Card className="flex flex-col gap-3 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">
        {integration ? t("editTitle", { name: integration.name }) : t("new")}
      </h2>
      <IntegrationFields form={form} keepToken={Boolean(integration)} set={set} />
      <div className="flex items-center gap-3">
        <Button disabled={!ready || mutation.isPending} onClick={() => parsed.success && mutation.mutate(parsed.data)}>
          {mutation.isPending ? common("saving") : integration ? common("save") : t("create")}
        </Button>
        {integration ? <Button onClick={onDone} variant="ghost">{common("cancel")}</Button> : null}
      </div>
      <FormError error={mutation.error} />
    </Card>
  );
}

function IntegrationFields(props: { form: IntegrationForm; keepToken: boolean; set: (k: keyof IntegrationForm) => (v: string) => void }) {
  const t = useTranslations("admin.integrations");
  const { form, set } = props;
  const text = (key: keyof IntegrationForm, label: string, type = "text") => (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={`i-${key}`}>{label}</Label>
      <Input autoComplete="off" id={`i-${key}`} onChange={(e) => set(key)(e.target.value)} type={type} value={form[key]} />
    </div>
  );
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {text("name", t("name"))}
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="i-provider">{t("provider")}</Label>
        <Listbox
          id="i-provider"
          onChange={set("provider")}
          options={PROVIDERS.map((p) => ({ value: p, label: INTEGRATION_NAMES[p] ?? p, icon: <IntegrationMark provider={p} /> }))}
          value={form.provider}
        />
      </div>
      {text("base_url", t("baseUrl"))}
      {text("username", t("username"))}
      {text("token", props.keepToken ? t("tokenKeep") : t("token"), "password")}
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="i-squad">{t("squads")}</Label>
        <ProjectPicker id="i-squad" onChange={(squads) => set("squad")(squads.join(", ") || ALL)} value={splitList(form.squad)} />
      </div>
    </div>
  );
}
