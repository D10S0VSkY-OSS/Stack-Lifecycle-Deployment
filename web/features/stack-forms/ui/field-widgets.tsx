"use client";

import { useRef, useState, type ReactNode } from "react";
import { Input, Select, Switch, Textarea } from "@sld/ui";
import { KeyValueEditor, MultiSelect, TagInput } from "@sld/ui/collection-inputs";
import { useTranslations } from "@/lib/i18n-client";
import type { FormField, Widget } from "../types";
import { SECRET_PLACEHOLDER } from "../lib/values";
import { GroupWidget, RowsWidget } from "./composite-widgets";

export interface WidgetProps {
  id: string;
  field: FormField;
  value: unknown;
  onChange: (value: unknown) => void;
  invalid?: boolean;
  describedBy?: string;
}

const text = (v: unknown) => (v === undefined || v === null ? "" : String(v));
const strings = (v: unknown) => (Array.isArray(v) ? v.map(String) : []);
const stringMap = (v: unknown): Record<string, string> =>
  v && typeof v === "object" && !Array.isArray(v)
    ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, text(x)]))
    : {};
const aria = (p: WidgetProps) => ({
  "aria-describedby": p.describedBy,
  "aria-invalid": p.invalid || undefined,
  id: p.id,
});

function NumberWidget(p: WidgetProps) {
  const read = (raw: string) => (raw === "" ? "" : Number(raw));
  return <Input {...aria(p)} onChange={(e) => p.onChange(read(e.target.value))} type="number" value={text(p.value)} />;
}

function SelectWidget(p: WidgetProps) {
  const t = useTranslations("stackForm.input");
  const asNumber = p.field.kind === "number";
  const pick = (raw: string) => p.onChange(raw === "" ? "" : asNumber ? Number(raw) : raw);
  return (
    <Select {...aria(p)} onChange={(e) => pick(e.target.value)} value={text(p.value)}>
      <option value="">{t("choose")}</option>
      {p.field.options.map((o) => <option key={o} value={o}>{o}</option>)}
    </Select>
  );
}

function TagsWidget(p: WidgetProps) {
  const t = useTranslations("stackForm.input");
  return (
    <TagInput
      id={p.id}
      invalid={p.invalid}
      onChange={p.onChange}
      placeholder={t("addTag")}
      removeLabel={t("removeTag", { tag: "{tag}" })}
      suggestions={p.field.options}
      value={strings(p.value)}
    />
  );
}

function KeyValueWidget(p: WidgetProps) {
  const t = useTranslations("stackForm.input");
  const labels = { key: t("key"), value: t("value"), add: t("add"), remove: t("remove") };
  return <KeyValueEditor id={p.id} labels={labels} onChange={p.onChange} value={stringMap(p.value)} />;
}

/** A secret the API masked shows empty with a hint; left empty it stays as stored. */
function PasswordWidget(p: WidgetProps) {
  const t = useTranslations("stackForm.input");
  const seen = useRef(false); // values load after mount: latch once the mask shows up
  if (p.value === SECRET_PLACEHOLDER) seen.current = true;
  const masked = seen.current;
  const shown = p.value === SECRET_PLACEHOLDER ? "" : text(p.value);
  return (
    <Input
      {...aria(p)}
      autoComplete="new-password"
      onChange={(e) => p.onChange(e.target.value || (masked ? SECRET_PLACEHOLDER : ""))}
      placeholder={masked ? t("secretStored") : undefined}
      type="password"
      value={shown}
    />
  );
}

/** Free JSON: invalid text is kept as typed so the type check can flag it. */
function JsonWidget(p: WidgetProps) {
  const [draft, setDraft] = useState(() => JSON.stringify(p.value ?? null, null, 2));
  const write = (raw: string) => {
    setDraft(raw);
    try {
      p.onChange(JSON.parse(raw));
    } catch {
      p.onChange(raw);
    }
  };
  return <Textarea {...aria(p)} code onChange={(e) => write(e.target.value)} value={draft} />;
}

export const WIDGET_COMPONENTS: Record<Widget, (p: WidgetProps) => ReactNode> = {
  text: (p) => <Input {...aria(p)} onChange={(e) => p.onChange(e.target.value)} value={text(p.value)} />,
  password: PasswordWidget,
  textarea: (p) => <Textarea {...aria(p)} onChange={(e) => p.onChange(e.target.value)} value={text(p.value)} />,
  number: NumberWidget,
  select: SelectWidget,
  toggle: (p) => <Switch checked={p.value === true} id={p.id} onCheckedChange={p.onChange} />,
  tags: TagsWidget,
  multiselect: (p) => (
    <MultiSelect label={p.field.label} onChange={p.onChange} options={p.field.options} value={strings(p.value)} />
  ),
  keyvalue: KeyValueWidget,
  json: JsonWidget,
  group: GroupWidget,
  rows: RowsWidget,
};

export function FieldWidget(props: WidgetProps) {
  const Component = WIDGET_COMPONENTS[props.field.widget] ?? JsonWidget;
  return <Component {...props} />;
}
