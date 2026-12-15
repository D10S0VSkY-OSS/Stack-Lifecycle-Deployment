"use client";

import { useState } from "react";
import { Button, Card } from "@sld/ui";
import type { Deployment } from "@/lib/sld";
import { useTranslations } from "@/lib/i18n-client";
import { useDeployApi } from "../lib/use-deploy-api";
import { editDeploySchema, fieldErrors, toUpdatePayload, type EditDeployForm } from "../lib/deploy-form";
import { currentDefinition } from "../lib/run-deploy";
import type { DeployAction } from "../lib/use-deploy-action";
import type { DeploymentExtras } from "../types";
import { useStackIdByName } from "@/features/stack-forms/lib/queries";
import { useVariablesEditor } from "@/features/stack-forms/lib/use-variables-editor";
import { VariablesEditor } from "@/features/stack-forms/ui/variables-editor";
import { TextFields, type Values } from "./definition-fields";
import { OutputRefPicker } from "./output-ref-picker";
import { RepoFields } from "./repo-fields";
import { useTagSuggestions } from "../lib/use-deploy-names";

const KEYS = ["webhook_url"] as const;

function initial(d: Deployment & DeploymentExtras): EditDeployForm {
  return {
    stack_branch: d.stack_branch ?? "",
    project_path: d.project_path ?? "",
    tfvar_file: d.tfvar_file ?? "",
    tf_version: d.tf_version ?? "",
    tags: (d.tags ?? []).join(", "),
    webhook_url: "",
    variables: JSON.stringify(currentDefinition(d).variables, null, 2),
  };
}

/** Edit a deployment, then plan it (PATCH …/plan) or plan + apply it (PATCH …/{id}). */
export function DeployEditForm(props: { deploy: Deployment & DeploymentExtras; action: DeployAction; onDone: () => void }) {
  const t = useTranslations("deploys");
  const id = String(props.deploy.id);
  const [form, setForm] = useState<EditDeployForm>(() => initial(props.deploy));
  const [errors, setErrors] = useState<Values>({});
  const set = (key: string, value: string) => setForm((f) => ({ ...f, [key]: value }));
  const setVariables = (json: string) => set("variables", json);
  const stackId = useStackIdByName(props.deploy.stack_name);
  const editor = useVariablesEditor(stackId, props.deploy.environment, form.variables, setVariables);
  const deployApi = useDeployApi();
  const tagSuggestions = useTagSuggestions();
  const save = (mode: "plan" | "apply") => {
    const parsed = editDeploySchema.safeParse(form);
    setErrors(parsed.success ? {} : fieldErrors(parsed.error));
    if (!editor.validate() || !parsed.success) return;
    props.action.run(`edit-${mode}`, () => deployApi.update(mode, id, toUpdatePayload(parsed.data)), props.onDone);
  };
  const busy = props.action.pending !== null;
  return (
    <Card className="flex flex-col gap-3 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">{t("edit.title")}</h2>
      <div className="grid gap-3 sm:grid-cols-3">
        <RepoFields
          errors={errors}
          onChange={set}
          prefix="e"
          stackId={stackId}
          tagSuggestions={tagSuggestions}
          values={form}
        />
        <TextFields errors={errors} keys={KEYS} onChange={set} prefix="e" values={form} />
      </div>
      <p className="text-xs text-muted-foreground">{t("edit.webhookHint")}</p>
      <VariablesEditor
        editor={editor}
        idPrefix="e"
        json={form.variables}
        jsonError={errors.variables && t(`errors.${errors.variables}`)}
        onJsonChange={setVariables}
      />
      <OutputRefPicker
        editor={editor}
        idPrefix="e"
        json={form.variables}
        onJsonChange={setVariables}
        project={props.deploy.squad}
      />
      <div className="flex flex-wrap items-center gap-3">
        <Button disabled={busy} onClick={() => save("plan")} variant="outline">{t("edit.savePlan")}</Button>
        <Button disabled={busy} onClick={() => save("apply")}>{t("edit.saveApply")}</Button>
        <Button onClick={props.onDone} variant="ghost">{t("edit.cancel")}</Button>
      </div>
    </Card>
  );
}
