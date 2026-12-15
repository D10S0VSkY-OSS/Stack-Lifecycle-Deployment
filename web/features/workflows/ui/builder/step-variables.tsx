"use client";

import { useState } from "react";
import { useStacks } from "@/features/stacks/lib/queries";
import { useVariablesEditor } from "@/features/stack-forms/lib/use-variables-editor";
import { VariablesEditor } from "@/features/stack-forms/ui/variables-editor";
import type { StepDef } from "../../types";
import { withVariable } from "@/features/deployments/lib/output-ref";
import { StepOutputRef } from "./step-output-ref";
import { KeyValueVariables } from "./variables-editor";

type Props = { id: string; step: StepDef; onChange: (variables: Record<string, unknown>) => void };

const asObject = (text: string): Record<string, unknown> | null => {
  try {
    const value: unknown = JSON.parse(text || "{}");
    return value && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>) : null;
  } catch {
    return null;
  }
};

/** A stack step's variables through the stack's own deploy form (GET
 * /stacks/{id}/form), like a manual deployment; key/value when it has none. */
export function StepVariables({ id, step, onChange }: Props) {
  const stackId = (useStacks().data ?? []).find((s) => s.stack_name === step.stack_name)?.id;
  const [json, setJsonText] = useState(() => JSON.stringify(step.variables ?? {}, null, 2));
  const setJson = (text: string) => {
    setJsonText(text);
    const parsed = asObject(text);
    if (parsed) onChange(parsed);
  };
  const editor = useVariablesEditor(stackId, step.environment ?? "", json, setJson);
  const keyValue = !editor.form && !editor.loading;
  const pick = (variable: string, token: string) => {
    if (keyValue) onChange({ ...(step.variables ?? {}), [variable]: token });
    else if (editor.form && !editor.jsonMode) editor.set(variable, token);
    else setJson(withVariable(json, variable, token));
  };
  return (
    <>
      {keyValue ? (
        <KeyValueVariables onChange={onChange} stackName={step.stack_name} value={step.variables ?? {}} />
      ) : (
        <VariablesEditor editor={editor} idPrefix={`${id}-vars`} json={json} onJsonChange={setJson} />
      )}
      <StepOutputRef id={id} onPick={pick} upstream={step.needs ?? []} />
    </>
  );
}
