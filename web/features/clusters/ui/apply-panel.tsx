"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { Button, Label, Switch, Textarea } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { useClustersApi } from "../lib/use-clusters";

/** Server-side apply of pasted YAML; dry run on until the person turns it off. */
export function ApplyPanel({ clusterId }: { clusterId: string }) {
  const t = useTranslations("clusters");
  const api = useClustersApi();
  const qc = useQueryClient();
  const manifestId = useId();
  const dryRunId = useId();
  const [manifest, setManifest] = useState("");
  const [dryRun, setDryRun] = useState(true);
  const apply = useMutation({
    mutationFn: () => api.apply(clusterId, manifest, dryRun),
    onSuccess: (result) => {
      if (!result.dry_run) void qc.invalidateQueries({ queryKey: ["cluster"] });
    },
  });
  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(e) => {
        e.preventDefault();
        apply.mutate();
      }}
    >
      <p className="text-sm text-muted-foreground">{t("apply.intro")}</p>
      <Label htmlFor={manifestId}>{t("apply.manifest")}</Label>
      <Textarea className="min-h-64" code id={manifestId} onChange={(e) => setManifest(e.target.value)} value={manifest} />
      <span className="flex items-center gap-2">
        <Switch checked={dryRun} id={dryRunId} onCheckedChange={setDryRun} />
        <Label htmlFor={dryRunId}>{t("apply.dryRun")}</Label>
      </span>
      <div>
        <Button disabled={!manifest.trim() || apply.isPending} type="submit">{t("apply.submit")}</Button>
      </div>
      {apply.error ? <p className="text-sm text-destructive" role="alert">{apply.error.message}</p> : null}
      {apply.data ? (
        <div role="status">
          <p className="text-sm font-medium">{apply.data.dry_run ? t("apply.validated") : t("apply.applied")}</p>
          <ul className="list-disc pl-5 font-mono text-xs">
            {apply.data.objects.map((o) => (
              <li key={`${o.kind}/${o.namespace ?? ""}/${o.name}`}>{`${o.kind} ${o.namespace ? `${o.namespace}/` : ""}${o.name}`}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </form>
  );
}
