"use client";

import { Input, Label, Select } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import type { FormField, Scalar, StackFormSchema } from "../../types";
import { coerce } from "../../lib/designer";

type Rule = FormField["visible_when"];

const CONDITION_KINDS = new Set(["string", "number", "bool"]);

/** "Show this field only when <other field> equals <value>". */
export function VisibleWhenEditor({
  form,
  name,
  onChange,
}: {
  form: StackFormSchema;
  name: string;
  onChange: (rule: Rule) => void;
}) {
  const t = useTranslations("stackForm.designer.props");
  const rule = form.fields[name]?.visible_when ?? null;
  const candidates = Object.entries(form.fields).filter(
    // A condition on a secret would reveal it; the API refuses those too.
    ([other, f]) => other !== name && f.status !== "removed" && !f.sensitive && CONDITION_KINDS.has(f.kind),
  );
  const target = rule ? form.fields[rule.field] : undefined;
  const pickField = (field: string) => onChange(field ? { field, equals: rule?.equals ?? null } : null);
  const setEquals = (text: string) =>
    rule && target && onChange({ ...rule, equals: coerce(target.kind, text) as Scalar });
  const choices = target?.kind === "bool" ? ["true", "false"] : (target?.options ?? []);
  const idBase = `vw-${name}`;
  return (
    <fieldset className="m-0 flex min-w-0 flex-col gap-1.5 border-0 p-0">
      <legend className="sld-label mb-1.5">{t("visibleWhen")}</legend>
      <div className="grid grid-cols-2 gap-2">
        <div className="flex flex-col gap-1">
          <Label htmlFor={`${idBase}-field`}>{t("visibleField")}</Label>
          <Select id={`${idBase}-field`} onChange={(e) => pickField(e.target.value)} value={rule?.field ?? ""}>
            <option value="">{t("always")}</option>
            {candidates.map(([other, f]) => <option key={other} value={other}>{f.label || other}</option>)}
          </Select>
        </div>
        {rule ? (
          <div className="flex flex-col gap-1">
            <Label htmlFor={`${idBase}-equals`}>{t("visibleEquals")}</Label>
            {choices.length ? (
              <Select id={`${idBase}-equals`} onChange={(e) => setEquals(e.target.value)} value={String(rule.equals ?? "")}>
                <option value="" />
                {choices.map((c) => <option key={c} value={c}>{c}</option>)}
              </Select>
            ) : (
              <Input id={`${idBase}-equals`} onChange={(e) => setEquals(e.target.value)} value={String(rule.equals ?? "")} />
            )}
          </div>
        ) : null}
      </div>
    </fieldset>
  );
}
