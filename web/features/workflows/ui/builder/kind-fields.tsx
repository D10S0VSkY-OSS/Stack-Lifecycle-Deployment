"use client";

import type { ComponentType } from "react";
import { Label, Switch } from "@sld/ui";
import { useStacks } from "@/features/stacks/lib/queries";
import { useTranslations } from "@/lib/i18n-client";
import { kindOf } from "../../lib/definition";
import type { ConditionOp, NodeKind, StepDef, Steps } from "../../types";
import { SelectField, TextField } from "./field";
import { StepVariables } from "./step-variables";

export type KindFieldsProps = {
  id: string;
  step: StepDef;
  steps: Steps;
  patch: (p: Partial<StepDef>) => void;
};

const OPS: ConditionOp[] = ["eq", "ne", "gt", "lt", "contains", "exists", "truthy"];
const splitList = (v: string) => v.split(",").map((s) => s.trim()).filter(Boolean);

function Approvers({ id, step, patch }: KindFieldsProps) {
  const t = useTranslations("workflows");
  return (
    <TextField
      id={`${id}-approvers`}
      label={t("approvers")}
      onChange={(v) => patch({ approvers: splitList(v) })}
      value={(step.approvers ?? []).join(", ")}
    />
  );
}

function StackFields(props: KindFieldsProps) {
  const { id, step, patch } = props;
  const t = useTranslations("workflows");
  const stacks = useStacks().data ?? [];
  const options = stacks.map((s) => ({ value: s.stack_name, label: s.stack_name }));
  return (
    <>
      <SelectField id={`${id}-stack`} label={t("stack")} onChange={(v) => patch({ stack_name: v })} options={options} placeholder={t("pickStack")} value={step.stack_name} />
      <TextField id={`${id}-env`} label={t("environment")} onChange={(v) => patch({ environment: v })} value={step.environment} />
      <StepVariables id={id} key={`${id}-${step.stack_name ?? ""}`} onChange={(variables) => patch({ variables })} step={step} />
      <div className="flex items-center gap-2">
        <Switch checked={Boolean(step.requiresApproval)} id={`${id}-approval`} onCheckedChange={(v) => patch({ requiresApproval: v })} />
        <Label htmlFor={`${id}-approval`}>{t("requiresApproval")}</Label>
      </div>
      {step.requiresApproval ? <Approvers {...props} /> : null}
    </>
  );
}

const stepOptions = (steps: Steps, keep: (s: StepDef) => boolean) =>
  Object.entries(steps)
    .filter(([, s]) => keep(s))
    .map(([k, s]) => ({ value: k, label: s.name || k }));

function ConditionFields({ id, step, steps, patch }: KindFieldsProps) {
  const t = useTranslations("workflows");
  const cond = step.condition ?? { node: "", output: "", op: "eq" as const };
  const set = (p: Partial<typeof cond>) => patch({ condition: { ...cond, ...p } });
  return (
    <>
      <SelectField id={`${id}-cnode`} label={t("conditionNode")} onChange={(node) => set({ node })} options={stepOptions(steps, (s) => kindOf(s) === "stack")} placeholder="—" value={cond.node} />
      <TextField id={`${id}-cout`} label={t("conditionOutput")} onChange={(output) => set({ output })} value={cond.output} />
      <SelectField id={`${id}-cop`} label={t("conditionOp")} onChange={(op) => set({ op: op as ConditionOp })} options={OPS.map((o) => ({ value: o, label: t(`ops.${o}`) }))} value={cond.op ?? "eq"} />
      <TextField id={`${id}-cval`} label={t("conditionValue")} onChange={(value) => set({ value })} value={String(cond.value ?? "")} />
    </>
  );
}

function RollbackFields({ id, step, steps, patch }: KindFieldsProps) {
  const t = useTranslations("workflows");
  return (
    <SelectField id={`${id}-target`} label={t("rollbackTarget")} onChange={(target) => patch({ target })} options={stepOptions(steps, (s) => kindOf(s) === "stack")} placeholder="—" value={step.target} />
  );
}

function DelayFields({ id, step, patch }: KindFieldsProps) {
  const t = useTranslations("workflows");
  return (
    <TextField id={`${id}-delay`} label={t("delaySeconds")} onChange={(v) => patch({ delay_seconds: Number(v) || undefined })} type="number" value={step.delay_seconds} />
  );
}

function NotifyFields({ id, step, patch }: KindFieldsProps) {
  const t = useTranslations("workflows");
  return <TextField id={`${id}-msg`} label={t("message")} onChange={(message) => patch({ message })} value={step.message} />;
}

/** Fields specific to each kind of step; kinds without settings render nothing. */
export const KIND_FIELDS: Record<NodeKind, ComponentType<KindFieldsProps> | null> = {
  stack: StackFields,
  rollback: RollbackFields,
  approval: Approvers,
  condition: ConditionFields,
  delay: DelayFields,
  notify: NotifyFields,
  join: null,
  trigger: null,
};
