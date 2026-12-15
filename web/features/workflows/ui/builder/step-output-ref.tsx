"use client";

import { useState } from "react";
import { Button } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { stepOutputRef } from "@/features/deployments/lib/output-ref";
import { SelectField, TextField } from "./field";

/** Points a variable at an output of a step that runs before this one. */
export function StepOutputRef({ id, upstream, onPick }: {
  id: string;
  upstream: string[];
  onPick: (variable: string, token: string) => void;
}) {
  const t = useTranslations("workflows.outputRef");
  const [step, setStep] = useState("");
  const [output, setOutput] = useState("");
  const [variable, setVariable] = useState("");
  if (upstream.length === 0) return null;
  const pick = () => {
    onPick(variable.trim(), stepOutputRef(step, output.trim()));
    setOutput("");
  };
  return (
    <details className="rounded-md border border-border p-3">
      <summary className="cursor-pointer text-sm font-medium">{t("title")}</summary>
      <div className="mt-3 flex flex-col gap-2">
        <SelectField id={`${id}-ref-step`} label={t("step")} onChange={setStep}
          options={upstream.map((k) => ({ value: k, label: k }))} placeholder={t("pickStep")} value={step} />
        <TextField id={`${id}-ref-output`} label={t("output")} onChange={setOutput} value={output} />
        <TextField id={`${id}-ref-variable`} label={t("variable")} onChange={setVariable} value={variable} />
        <Button disabled={!step || !output.trim() || !variable.trim()} onClick={pick} size="sm" type="button" variant="outline">
          {t("insert")}
        </Button>
      </div>
    </details>
  );
}
