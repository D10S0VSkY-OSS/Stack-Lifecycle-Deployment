"use client";

import { useMutation } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button, Card, Select } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { useDeployApi } from "../lib/use-deploy-api";
import { fieldErrors, newDeploySchema, toCreatePayload } from "../lib/deploy-form";
import { useNewDeploy } from "../lib/use-new-deploy";
import { useTagSuggestions } from "../lib/use-deploy-names";
import { useVariablesEditor } from "@/features/stack-forms/lib/use-variables-editor";
import { VariablesEditor } from "@/features/stack-forms/ui/variables-editor";
import { type Values } from "./definition-fields";
import { NameField } from "./name-field";
import { OutputRefPicker } from "./output-ref-picker";
import { RepoFields } from "./repo-fields";
import { FormField } from "./form-field";
import { PlaceFields, usePlaces } from "./place-fields";

type Mode = "plan" | "apply";

/** New or cloned deployment (v2): "plan" runs a plan first, "apply" plan and apply. */
export function NewDeployForm({ fromId, stack }: { fromId: string | null; stack: string | null }) {
  const t = useTranslations("deploys");
  const router = useRouter();
  const { form, set, stacks, stackId } = useNewDeploy(fromId, stack);
  const setVariables = (json: string) => set("variables", json);
  const { environmentSlug } = usePlaces(form.squad, form.environment);
  const tagSuggestions = useTagSuggestions();
  const editor = useVariablesEditor(stackId, environmentSlug, form.variables, setVariables);
  const [errors, setErrors] = useState<Values>({});
  const deployApi = useDeployApi();
  const create = useMutation({
    mutationFn: ({ mode, body }: { mode: Mode; body: Record<string, unknown> }) => deployApi.create(mode, body),
    onSuccess: () => router.push("/deploys"),
  });
  const submit = (mode: Mode) => {
    const parsed = newDeploySchema.safeParse(form);
    setErrors(parsed.success ? {} : fieldErrors(parsed.error));
    const variablesOk = editor.validate();
    if (parsed.success && variablesOk) create.mutate({
      mode,
      // A clone names its source so masked secrets keep the source's values.
      body: { ...toCreatePayload(parsed.data), source_deploy_id: fromId ? Number(fromId) : undefined },
    });
  };

  return (
    <Card className="flex flex-col gap-4 p-5">
      <div className="grid gap-3 sm:grid-cols-2">
        <FormField error={errors.stack_name && t(`errors.${errors.stack_name}`)} id="d-stack_name" label={t("fields.stack_name")}>
          <Select id="d-stack_name" onChange={(e) => set("stack_name", e.target.value)} value={form.stack_name}>
            <option value="">{t("fields.pickStack")}</option>
            {stacks.map((s) => (
              <option key={s.id} value={s.stack_name}>{s.stack_name}</option>
            ))}
          </Select>
        </FormField>
        <PlaceFields environment={form.environment} errors={errors} onChange={set} squad={form.squad} />
        <NameField environmentSlug={environmentSlug} errors={errors} form={form} onChange={set} />
        <RepoFields
          errors={errors}
          onChange={set}
          prefix="d"
          stackId={stackId}
          tagSuggestions={tagSuggestions}
          values={form}
        />
      </div>
      <VariablesEditor
        editor={editor}
        idPrefix="d"
        json={form.variables}
        jsonError={errors.variables && t(`errors.${errors.variables}`)}
        onJsonChange={setVariables}
      />
      <OutputRefPicker editor={editor} idPrefix="d" json={form.variables} onJsonChange={setVariables} project={form.squad} />
      <p className="text-xs text-muted-foreground">{t("new.hint")}</p>
      <div className="flex flex-wrap items-center gap-3">
        <Button disabled={create.isPending} onClick={() => submit("plan")} variant="outline">{t("new.plan")}</Button>
        <Button disabled={create.isPending} onClick={() => submit("apply")}>{t("new.apply")}</Button>
        <Button onClick={() => router.push("/deploys")} variant="ghost">{t("edit.cancel")}</Button>
      </div>
      {create.error ? <p className="text-sm text-destructive" role="alert">{create.error.message}</p> : null}
    </Card>
  );
}
