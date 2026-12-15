"use client";

import { useState, type ReactNode } from "react";
import { Button, Input, Label, Select, Switch, Textarea } from "@sld/ui";
import { Combobox } from "@sld/ui/combobox";
import { KeyValueEditor, TagInput } from "@sld/ui/collection-inputs";
import { useTranslations } from "@/lib/i18n-client";
import { engineFields, readOptions, writeOption, type EngineOption, type OptionKind } from "../lib/engine-fields";

type EditorProps = { id: string; option: EngineOption; value: unknown; onChange: (value: unknown) => void };

const text = (v: unknown) => (v === undefined || v === null ? "" : String(v));
const TRISTATE: Record<string, boolean | undefined> = { "": undefined, on: true, off: false };
const tristateOf = (v: unknown) => (v === true ? "on" : v === false ? "off" : "");

function JsonOption({ id, value, onChange }: EditorProps) {
  const [draft, setDraft] = useState(() => (value === undefined ? "" : JSON.stringify(value, null, 2)));
  const write = (raw: string) => {
    setDraft(raw);
    try {
      onChange(raw.trim() ? JSON.parse(raw) : undefined);
    } catch {
      // keep the draft; the engine check reports the bad value on submit
    }
  };
  return <Textarea className="min-h-16" code id={id} onChange={(e) => write(e.target.value)} value={draft} />;
}

function TristateOption({ id, value, onChange }: EditorProps) {
  const t = useTranslations("stackForm.newStack.tristate");
  return (
    <Select id={id} onChange={(e) => onChange(TRISTATE[e.target.value])} value={tristateOf(value)}>
      <option value="">{t("default")}</option>
      <option value="on">{t("on")}</option>
      <option value="off">{t("off")}</option>
    </Select>
  );
}

function ListOption({ id, option, value, onChange }: EditorProps) {
  const t = useTranslations("stackForm.input");
  return (
    <TagInput
      id={id}
      onChange={onChange}
      placeholder={t("addTag")}
      removeLabel={t("removeTag", { tag: "{tag}" })}
      suggestions={option.choices ? [...option.choices] : undefined}
      value={Array.isArray(value) ? value.map(String) : []}
    />
  );
}

function MapOption({ id, value, onChange }: EditorProps) {
  const t = useTranslations("stackForm.input");
  const map = value && typeof value === "object" ? (value as Record<string, string>) : {};
  const labels = { key: t("key"), value: t("value"), add: t("add"), remove: t("remove") };
  return <KeyValueEditor id={id} labels={labels} onChange={onChange} value={map} />;
}

const EDITORS: Record<OptionKind, (p: EditorProps) => ReactNode> = {
  text: (p) => <Input id={p.id} onChange={(e) => p.onChange(e.target.value)} value={text(p.value)} />,
  toggle: (p) => <Switch checked={p.value === true} id={p.id} onCheckedChange={p.onChange} />,
  tristate: TristateOption,
  choice: (p) => (
    <Select id={p.id} onChange={(e) => p.onChange(e.target.value)} value={text(p.value)}>
      <option value="" />
      {p.option.choices?.map((c) => <option key={c} value={c}>{c}</option>)}
    </Select>
  ),
  list: ListOption,
  map: MapOption,
  json: JsonOption,
};

/** The options of the chosen engine as typed fields, plus the raw JSON for anything else. */
export function EngineOptionFields({
  iacType,
  json,
  onChange,
  suggestions = {},
}: {
  iacType: string;
  json: string;
  onChange: (json: string) => void;
  /** Values inferred for text options (e.g. Pulumi's stack): offered, never forced. */
  suggestions?: Record<string, string[]>;
}) {
  const t = useTranslations("stackForm.newStack");
  const [raw, setRaw] = useState(false);
  const options = engineFields(iacType);
  const values = readOptions(json);
  return (
    <div className="flex flex-col gap-3 sm:col-span-2">
      {options.length ? null : <p className="text-xs text-muted-foreground">{t("noEngineOptions")}</p>}
      <div className="grid gap-3 sm:grid-cols-2">
        {options.map((option) => {
          const offered = option.kind === "text" ? (suggestions[option.key] ?? []) : [];
          const Editor = EDITORS[option.kind];
          const id = `s-opt-${option.key}`;
          const write = (v: unknown) => onChange(writeOption(json, option.key, v));
          return (
            <div className="flex flex-col gap-1.5" key={`${iacType}-${option.key}`}>
              <Label className="font-mono" htmlFor={id}>{option.key}</Label>
              {offered.length ? (
                <Combobox id={id} onChange={write} options={offered.map((value) => ({ value }))} value={text(values[option.key])} />
              ) : (
                <Editor id={id} onChange={write} option={option} value={values[option.key]} />
              )}
            </div>
          );
        })}
      </div>
      {options.length ? (
        <div>
          <Button onClick={() => setRaw((r) => !r)} size="sm" type="button" variant="ghost">{t("advanced")}</Button>
        </div>
      ) : null}
      {raw ? (
        <Textarea aria-label={t("advanced")} code id="s-engine" onChange={(e) => onChange(e.target.value)} value={json} />
      ) : null}
    </div>
  );
}
