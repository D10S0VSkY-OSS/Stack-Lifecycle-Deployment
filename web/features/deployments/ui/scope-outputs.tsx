"use client";

import { useQuery } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Button, Card } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { useDeployApi } from "../lib/use-deploy-api";
import { PlaceFields } from "./place-fields";
import { Section, Terminal } from "./deploy-panels";

/** Outputs of every deployment in a project (and environment), non-sensitive only. */
export function ScopeOutputs() {
  const t = useTranslations("deploys");
  const [draft, setDraft] = useState({ squad: "", environment: "" });
  const [scope, setScope] = useState<typeof draft | null>(null);
  const deployApi = useDeployApi();
  const q = useQuery({
    queryKey: ["deploy-scope-outputs", scope?.squad, scope?.environment],
    queryFn: () => deployApi.scopeOutputs(scope?.squad ?? "", scope?.environment ?? ""),
    enabled: scope !== null,
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    setScope({ squad: draft.squad.trim(), environment: draft.environment.trim() });
  };
  return (
    <div className="flex max-w-4xl flex-col gap-4">
      <p className="text-sm text-muted-foreground">{t("outputs.intro")}</p>
      <Card className="p-5">
        <form className="flex flex-wrap items-end gap-3" onSubmit={submit}>
          <PlaceFields
            environment={draft.environment}
            errors={{}}
            onChange={(key, value) => setDraft((d) => ({ ...d, [key]: value }))}
            squad={draft.squad}
          />
          <Button type="submit">{t("outputs.search")}</Button>
        </form>
      </Card>
      {q.error ? <p className="text-sm text-destructive" role="alert">{q.error.message}</p> : null}
      {q.data?.length === 0 ? <p className="text-sm text-muted-foreground">{t("outputs.empty")}</p> : null}
      {q.data?.map((row) => (
        <Section key={row.deploy_id} title={`${row.deploy_name} · ${row.stack_name}`}>
          <Terminal>{JSON.stringify(row.outputs, null, 2)}</Terminal>
        </Section>
      ))}
    </div>
  );
}
