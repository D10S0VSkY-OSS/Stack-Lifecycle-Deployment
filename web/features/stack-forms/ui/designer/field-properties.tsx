"use client";

import type { ReactNode } from "react";
import { Input, Label, Select, Switch, Textarea } from "@sld/ui";
import { KeyValueEditor, TagInput } from "@sld/ui/collection-inputs";
import { useTranslations } from "@/lib/i18n-client";
import type { FormField, StackFormSchema } from "../../types";
import { coerce, updateField } from "../../lib/designer";
import { NEEDS_OPTIONS, WIDGETS } from "../../lib/widgets";
import { FieldWidget } from "../field-widgets";
import { VisibleWhenEditor } from "./visible-when-editor";

export interface FieldPropertiesProps {
  form: StackFormSchema;
  name: string;
  onChange: (form: StackFormSchema) => void;
}

function Row({ id, label, children }: { id: string; label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children}
    </div>
  );
}

const SCALAR_KINDS = new Set(["string", "number", "bool"]);

const asText = (map: Record<string, unknown>) =>
  Object.fromEntries(Object.entries(map).map(([k, v]) => [k, v === null || v === undefined ? "" : String(v)]));

/** Everything a person can change about one field. */
export function FieldProperties({ form, name, onChange }: FieldPropertiesProps) {
  const t = useTranslations("stackForm");
  const field = form.fields[name] as FormField;
  const patch = (changes: Partial<FormField>) => onChange(updateField(form, name, changes));
  const id = (key: string) => `fp-${name}-${key}`;
  const kvLabels = { key: t("input.key"), value: t("input.value"), add: t("input.add"), remove: t("input.remove") };
  return (
    <div className="flex flex-col gap-3">
      <p className="font-mono text-xs text-muted-foreground">{t("designer.props.kind", { kind: field.kind })}</p>
      <Row id={id("label")} label={t("designer.props.label")}>
        <Input id={id("label")} onChange={(e) => patch({ label: e.target.value })} value={field.label} />
      </Row>
      <Row id={id("help")} label={t("designer.props.help")}>
        <Textarea className="min-h-16" id={id("help")} onChange={(e) => patch({ help: e.target.value })} value={field.help} />
      </Row>
      <Row id={id("widget")} label={t("designer.props.widget")}>
        <Select id={id("widget")} onChange={(e) => patch({ widget: e.target.value as FormField["widget"] })} value={field.widget}>
          {WIDGETS[field.kind].map((w) => <option key={w} value={w}>{t(`widgets.${w}`)}</option>)}
        </Select>
      </Row>
      {NEEDS_OPTIONS.has(field.widget) ? (
        <Row id={id("options")} label={t("designer.props.options")}>
          <TagInput
            id={id("options")}
            onChange={(options) => patch({ options })}
            placeholder={t("input.addTag")}
            removeLabel={t("input.removeTag", { tag: "{tag}" })}
            value={field.options}
          />
        </Row>
      ) : null}
      {field.sensitive ? (
        <p className="text-xs text-muted-foreground">{t("designer.props.sensitive")}</p>
      ) : (
        <Row id={id("default")} label={t("designer.props.default")}>
          <FieldWidget field={field} id={id("default")} key={field.widget} onChange={(v) => patch({ default: v })} value={field.default} />
        </Row>
      )}
      <div className="flex items-center gap-2">
        <Switch checked={field.required} id={id("required")} onCheckedChange={(required) => patch({ required })} />
        <Label htmlFor={id("required")}>{t("designer.props.required")}</Label>
      </div>
      {field.kind === "string" ? (
        <Row id={id("pattern")} label={t("designer.props.pattern")}>
          <Input className="font-mono" id={id("pattern")} onChange={(e) => patch({ pattern: e.target.value || null })} value={field.pattern ?? ""} />
        </Row>
      ) : null}
      <VisibleWhenEditor form={form} name={name} onChange={(visible_when) => patch({ visible_when })} />
      {field.sensitive || !SCALAR_KINDS.has(field.kind) ? null : (
        <fieldset className="m-0 flex min-w-0 flex-col gap-1.5 border-0 p-0">
          <legend className="sld-label mb-1.5">{t("designer.props.envDefaults")}</legend>
          <KeyValueEditor
            id={id("env")}
            labels={kvLabels}
            onChange={(map) =>
              patch({ env_defaults: Object.fromEntries(Object.entries(map).map(([k, v]) => [k, coerce(field.kind, v)])) })
            }
            value={asText(field.env_defaults)}
          />
        </fieldset>
      )}
    </div>
  );
}
