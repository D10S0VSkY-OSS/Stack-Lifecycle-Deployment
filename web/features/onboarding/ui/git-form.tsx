"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Button, Card, Input } from "@sld/ui";
import { SegmentedControl } from "@sld/ui/segmented";
import { FormError } from "@/features/admin/ui/form-error";
import { INTEGRATION_NAMES } from "@/features/admin/ui/integration-mark";
import { useIntegrationsApi } from "@/features/admin/lib/use-integrations";
import { Field } from "@/features/stacks/ui/field";
import { useTranslations } from "@/lib/i18n-client";

const HOSTS = ["github", "gitlab"];

/** Step 2: a token for private repositories; public ones need none, so it can be skipped. */
export function GitForm({ connected, onDone }: { connected: boolean; onDone: () => void }) {
  const t = useTranslations("firstSteps.git");
  const steps = useTranslations("firstSteps");
  const common = useTranslations("common");
  const qc = useQueryClient();
  const api = useIntegrationsApi();
  const [provider, setProvider] = useState("github");
  const [token, setToken] = useState("");
  const save = useMutation({
    mutationFn: () => api.save(null, { name: provider, provider, base_url: "", username: "", token, squad: "*" }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["integrations"] });
      onDone();
    },
  });
  if (connected) {
    return (
      <Card className="flex flex-wrap items-center justify-between gap-3 p-6">
        <p className="m-0 text-sm">{t("connected")}</p>
        <Button onClick={onDone} variant="cta">{steps("next")}</Button>
      </Card>
    );
  }
  const submit = (event: FormEvent) => {
    event.preventDefault();
    save.mutate();
  };
  return (
    <Card className="p-6">
      <form className="flex flex-col gap-4" onSubmit={submit}>
        <SegmentedControl
          label={t("host")}
          onChange={setProvider}
          options={HOSTS.map((id) => ({ id, label: INTEGRATION_NAMES[id] ?? id }))}
          value={provider}
        />
        <Field help={t(`help.${provider}`)} id="git-token" label={t("token")}>
          <Input aria-describedby="git-token-help" autoComplete="off" id="git-token" onChange={(e) => setToken(e.target.value)} required type="password" value={token} />
        </Field>
        <FormError error={save.error} />
        <div className="flex flex-wrap items-center gap-3">
          <Button disabled={!token.trim() || save.isPending} type="submit" variant="cta">{save.isPending ? common("saving") : t("connect")}</Button>
          <Button onClick={onDone} type="button" variant="ghost">{t("skip")}</Button>
        </div>
      </form>
    </Card>
  );
}
