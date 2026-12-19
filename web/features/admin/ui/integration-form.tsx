"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type ComponentProps } from "react";
import { Button, Card, Input, Label } from "@sld/ui";
import { Listbox } from "@sld/ui/listbox";
import { useTranslations } from "@/lib/i18n-client";
import { ALL, ProjectPicker } from "@/features/workspaces/ui/project-picker";
import { integrationSchema, splitList, type IntegrationForm } from "../lib/forms";
import { useIntegrationsApi } from "../lib/use-integrations";
import { asks, complete, NEEDS, onlyAsked, PROVIDERS, tokenPage } from "../lib/integration-needs";
import type { Integration } from "../types";
import { FormError } from "./form-error";
import { INTEGRATION_NAMES, IntegrationMark } from "./integration-mark";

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
  // Without a name it takes the provider's; an edit keeps what was stored before.
  const named = { ...form, name: form.name.trim() || (INTEGRATION_NAMES[form.provider] ?? "") };
  const parsed = integrationSchema.safeParse(integration ? form : onlyAsked(named));
  const ready = parsed.success && complete(form) && (Boolean(integration) || Boolean(form.token));
  const set = (key: keyof IntegrationForm) => (v: string) => setForm((f) => ({ ...f, [key]: v }));
  return (
    <Card className="flex flex-col gap-3 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">
        {integration ? t("editTitle", { name: integration.name }) : t("new")}
      </h2>
      <IntegrationFields form={form} set={set} stored={integration} />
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

function IntegrationFields({ form, stored, set }: {
  form: IntegrationForm;
  stored: Integration | null;
  set: (k: keyof IntegrationForm) => (v: string) => void;
}) {
  const t = useTranslations("admin.integrations");
  const text = (key: keyof IntegrationForm, label: string, extra?: ComponentProps<typeof Input>) => (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={`i-${key}`}>{label}</Label>
      <Input autoComplete="off" id={`i-${key}`} onChange={(e) => set(key)(e.target.value)} value={form[key]} {...extra} />
    </div>
  );
  const url = form.provider === "gitlab" ? t("ownGitlab") : t("baseUrl");
  const example = form.provider === "jira" ? "https://acme.atlassian.net" : `https://${form.provider}.acme.com`;
  return (
    <>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="i-provider">{t("provider")}</Label>
          <Listbox
            id="i-provider"
            onChange={set("provider")}
            options={(stored ? [stored.provider] : PROVIDERS).map((p) => ({
              value: p, label: INTEGRATION_NAMES[p] ?? p, icon: <IntegrationMark provider={p} />,
            }))}
            value={form.provider}
          />
        </div>
        {asks(form, "base_url", stored?.base_url) ? text("base_url", url, { placeholder: example, type: "url" }) : null}
        {asks(form, "username", stored?.username) ? text("username", t("username")) : null}
        {/* "new-password": browsers ignore "off" and would fill in the password of this site. */}
        {text("token", stored ? t("tokenKeep") : t("token"), { autoComplete: "new-password", type: "password" })}
        {text("name", t("name"), { placeholder: INTEGRATION_NAMES[form.provider] })}
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="i-squad">{t("squads")}</Label>
          <ProjectPicker id="i-squad" onChange={(squads) => set("squad")(squads.join(", ") || ALL)} value={splitList(form.squad)} />
        </div>
      </div>
      <TokenHelp form={form} />
    </>
  );
}

function TokenHelp({ form }: { form: IntegrationForm }) {
  const t = useTranslations("admin.integrations");
  const page = tokenPage(form);
  return (
    <div className="flex flex-wrap items-center gap-3 text-sm text-muted-foreground">
      <p>{NEEDS[form.provider]?.git ? t("usedForGit") : t("notUsedYet")}</p>
      {page ? (
        <a className="sld-btn sld-btn-outline sld-btn-sm no-underline" href={page} rel="noreferrer" target="_blank">
          {t("createToken")}
        </a>
      ) : null}
    </div>
  );
}
