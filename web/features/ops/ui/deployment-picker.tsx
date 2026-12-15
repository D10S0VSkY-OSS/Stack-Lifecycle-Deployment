"use client";

import { useEffect, useState } from "react";
import { Input, Label } from "@sld/ui";
import { useDeployments } from "@/features/deployments/lib/use-deployments";
import { useTranslations } from "@/lib/i18n-client";
import type { Deployment } from "@/lib/sld";

/** What a person searches by: name, project and environment. */
export const deploymentLabel = (d: Deployment) => `${d.name} · ${d.squad} / ${d.environment}`;

/** Searchable deployment picker; answers the id of an exact match, else "". */
export function DeploymentPicker({ onChange }: { onChange: (id: string) => void }) {
  const t = useTranslations("ops.schedules");
  const { data } = useDeployments(false);
  const [text, setText] = useState("");
  const id = (data ?? []).find((d) => deploymentLabel(d) === text)?.id;
  // Matched again when the list arrives after the text (typed or pasted early).
  useEffect(() => onChange(id === undefined ? "" : String(id)), [id, onChange]);
  const unknown = Boolean(text) && id === undefined;
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor="s-deploy">{t("deployment")}</Label>
      <Input aria-invalid={unknown} autoComplete="off" id="s-deploy" list="s-deploy-list"
        onChange={(e) => setText(e.target.value)} placeholder={t("deploymentPlaceholder")} value={text} />
      <datalist id="s-deploy-list">
        {(data ?? []).map((d) => <option key={d.id} value={deploymentLabel(d)} />)}
      </datalist>
      {unknown ? <span className="text-xs text-destructive">{t("deploymentUnknown")}</span> : null}
    </div>
  );
}
