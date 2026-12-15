"use client";

import { useMutation } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button, Card } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { useVariablesEditor } from "@/features/stack-forms/lib/use-variables-editor";
import { VariablesEditor } from "@/features/stack-forms/ui/variables-editor";
import { usePlaces } from "@/features/deployments/ui/place-fields";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { importPayload, runImport, type ImportInfraForm } from "../../lib/import-infra";
import type { StackRecord } from "../../types";
import { ImportBlocksField } from "./import-blocks";
import { InfraFields } from "./infra-fields";

/** Brownfield adoption: plan with import blocks; the apply stays behind admin approval. */
export function ImportInfraFormCard({ stack }: { stack: StackRecord }) {
  const t = useTranslations("stacks.importInfra");
  const router = useRouter();
  const ws = useWorkspaces().current?.slug ?? "";
  const [form, setForm] = useState<ImportInfraForm>({
    name: "", squad: "", environment: "", branch: stack.branch, project_path: stack.project_path ?? "",
    tfvar_file: "", tf_version: "", variables: "{}", blocks: [{ address: "", id: "" }],
  });
  const [invalid, setInvalid] = useState<string | null>(null);
  const setVariables = (variables: string) => setForm((f) => ({ ...f, variables }));
  const { environmentSlug } = usePlaces(form.squad, form.environment);
  const editor = useVariablesEditor(stack.id, environmentSlug, form.variables, setVariables);
  const run = useMutation({
    mutationFn: (payload: Record<string, unknown>) => runImport(ws, payload),
    onSuccess: (res) => router.push(`/deploys/${res.deployment_id}`),
  });
  const submit = () => {
    const result = importPayload(stack.stack_name, form);
    setInvalid("field" in result ? t(`invalid.${result.field}`) : null);
    if (editor.validate() && result.ok) run.mutate(result.payload);
  };
  const error = invalid ?? (run.error ? String(run.error) : null);
  return (
    <Card className="flex flex-col gap-4 p-5">
      <InfraFields form={form} set={(k, v) => setForm((f) => ({ ...f, [k]: v }))} />
      <VariablesEditor editor={editor} idPrefix="i" json={form.variables} onJsonChange={setVariables} />
      <ImportBlocksField blocks={form.blocks} onChange={(blocks) => setForm((f) => ({ ...f, blocks }))} />
      <Button className="self-start" disabled={run.isPending} onClick={submit}>
        {run.isPending ? t("submitting") : t("submit")}
      </Button>
      {error ? <p className="text-sm text-destructive" role="alert">{error}</p> : null}
    </Card>
  );
}
