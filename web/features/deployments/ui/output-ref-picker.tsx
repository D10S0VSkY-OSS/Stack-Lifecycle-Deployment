"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Button, Input, Select } from "@sld/ui";
import type { VariablesEditorState } from "@/features/stack-forms/lib/use-variables-editor";
import { useTranslations } from "@/lib/i18n-client";
import { outputRef, withVariable } from "../lib/output-ref";
import { useDeployApi } from "../lib/use-deploy-api";
import { FormField } from "./form-field";

/** Points one variable at another deployment's output; the API reads it at every run. */
export function OutputRefPicker({ project, editor, json, onJsonChange, idPrefix }: {
  project: string;
  editor: VariablesEditorState;
  json: string;
  onJsonChange: (json: string) => void;
  idPrefix: string;
}) {
  const t = useTranslations("deploys.outputRef");
  const deployApi = useDeployApi();
  const [variable, setVariable] = useState("");
  const [choice, setChoice] = useState("");
  const q = useQuery({
    queryKey: ["deploy-scope-outputs", project, ""],
    queryFn: () => deployApi.scopeOutputs(project, ""),
    enabled: Boolean(project),
  });
  const fields = editor.form && !editor.jsonMode ? Object.keys(editor.form.fields) : null;
  const insert = () => {
    const [id, ...name] = choice.split(":");
    const token = outputRef(Number(id), name.join(":"));
    if (fields) editor.set(variable, token);
    else onJsonChange(withVariable(json, variable, token));
    setChoice("");
  };
  if (!project) return null;
  return (
    <details className="rounded-md border border-border p-3">
      <summary className="cursor-pointer text-sm font-medium">{t("title")}</summary>
      <p className="mt-2 text-xs text-muted-foreground">{t("hint")}</p>
      <div className="mt-3 grid items-end gap-3 sm:grid-cols-[1fr_2fr_auto]">
        <FormField id={`${idPrefix}-ref-variable`} label={t("variable")}>
          {fields ? (
            <Select id={`${idPrefix}-ref-variable`} onChange={(e) => setVariable(e.target.value)} value={variable}>
              <option value="">{t("pickVariable")}</option>
              {fields.map((f) => <option key={f} value={f}>{f}</option>)}
            </Select>
          ) : (
            <Input id={`${idPrefix}-ref-variable`} onChange={(e) => setVariable(e.target.value.trim())} value={variable} />
          )}
        </FormField>
        <FormField id={`${idPrefix}-ref-output`} label={t("output")}>
          <Select id={`${idPrefix}-ref-output`} onChange={(e) => setChoice(e.target.value)} value={choice}>
            <option value="">{q.data?.length === 0 ? t("none") : t("pickOutput")}</option>
            {q.data?.map((row) => (
              <optgroup key={row.deploy_id} label={`${row.deploy_name} · ${row.stack_name}`}>
                {Object.keys(row.outputs).map((name) => (
                  <option key={name} value={`${row.deploy_id}:${name}`}>{name}</option>
                ))}
              </optgroup>
            ))}
          </Select>
        </FormField>
        <Button disabled={!variable || !choice} onClick={insert} type="button" variant="outline">{t("insert")}</Button>
      </div>
    </details>
  );
}
