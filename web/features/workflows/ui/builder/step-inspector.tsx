"use client";

import { Button, Card } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { connect, disconnect, kindOf, needsOf, stageOf, wouldCycle } from "../../lib/definition";
import type { NodeWhen, StepDef, Steps } from "../../types";
import { SelectField, TextField } from "./field";
import { KIND_FIELDS } from "./kind-fields";

type Props = {
  stepKey: string | null;
  steps: Steps;
  onChange: (steps: Steps) => void;
  onRemove: (key: string) => void;
};

const WHENS: NodeWhen[] = ["success", "failure", "always", "true", "false"];

/** Keyboard-friendly way to connect: tick the steps this one waits for. */
function DependsOn({ stepKey, steps, onChange }: { stepKey: string; steps: Steps; onChange: (s: Steps) => void }) {
  const t = useTranslations("workflows");
  const needs = needsOf(steps, stepKey);
  const others = Object.keys(steps).filter((k) => k !== stepKey);
  const toggle = (key: string, on: boolean) =>
    onChange(on ? connect(steps, key, stepKey) : disconnect(steps, key, stepKey));
  return (
    <fieldset className="m-0 flex flex-col gap-1.5 border-0 p-0">
      <legend className="mb-1.5 p-0 text-sm font-medium">{t("dependsOn")}</legend>
      {others.length === 0 ? <p className="text-xs text-muted-foreground">{t("noDeps")}</p> : null}
      {others.map((key) => (
        <label className="flex items-center gap-2 text-sm" key={key}>
          <input
            checked={needs.includes(key)}
            disabled={!needs.includes(key) && wouldCycle(steps, key, stepKey)}
            onChange={(e) => toggle(key, e.target.checked)}
            type="checkbox"
          />
          <span className="font-mono">{steps[key]?.name || key}</span>
        </label>
      ))}
    </fieldset>
  );
}

/** Edits the selected step: name, stage, gate, dependencies and kind fields. */
export function StepInspector({ stepKey, steps, onChange, onRemove }: Props) {
  const t = useTranslations("workflows");
  const step = stepKey ? steps[stepKey] : undefined;
  if (!stepKey || !step) {
    return <p className="text-sm text-muted-foreground">{t("noSelection")}</p>;
  }
  const patch = (p: Partial<StepDef>) => onChange({ ...steps, [stepKey]: { ...step, ...p } });
  const id = `step-${stepKey}`;
  const Fields = KIND_FIELDS[kindOf(step)];
  const afterCondition = needsOf(steps, stepKey).some((k) => kindOf(steps[k] ?? {}) === "condition");
  const whens = WHENS.filter((w) => afterCondition || (w !== "true" && w !== "false"));
  return (
    <Card aria-labelledby={`${id}-title`} className="flex flex-col gap-3 p-4" role="region">
      <h2 className="text-sm font-semibold" id={`${id}-title`}>
        {t("inspector")} · {t(`kinds.${kindOf(step)}`)} · <span className="font-mono">{stepKey}</span>
      </h2>
      <TextField id={`${id}-name`} label={t("stepName")} onChange={(name) => patch({ name: name || undefined })} value={step.name} />
      <TextField id={`${id}-stage`} label={t("stage")} onChange={(stage) => patch({ stage: stage || undefined })} value={stageOf(step)} />
      {Fields ? <Fields id={id} patch={patch} step={step} steps={steps} /> : null}
      <SelectField
        id={`${id}-when`}
        label={t("when.label")}
        onChange={(w) => patch({ when: w as NodeWhen })}
        options={whens.map((w) => ({ value: w, label: t(`when.${w}`) }))}
        value={step.when ?? "success"}
      />
      <DependsOn onChange={onChange} stepKey={stepKey} steps={steps} />
      <Button onClick={() => onRemove(stepKey)} size="sm" variant="ghost">
        {t("removeStep")}
      </Button>
    </Card>
  );
}
