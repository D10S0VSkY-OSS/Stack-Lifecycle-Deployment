"use client";

import { useState } from "react";
import { Button, Input } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { useStackVariables } from "@/features/stacks/lib/queries";

type Props = {
  stackName: string | undefined;
  value: Record<string, unknown>;
  onChange: (value: Record<string, unknown>) => void;
};

const text = (v: unknown) => (typeof v === "string" ? v : v === undefined ? "" : JSON.stringify(v));

/** Fallback for stacks without a form: declared variables (defaults as
 * placeholders) plus free key/values. */
export function KeyValueVariables({ stackName, value, onChange }: Props) {
  const t = useTranslations("workflows");
  const declared = useStackVariables(stackName || undefined).data ?? {};
  const [extra, setExtra] = useState("");
  const names = [...new Set([...Object.keys(declared), ...Object.keys(value)])];
  const set = (name: string, raw: string) => {
    const next = { ...value };
    if (raw === "") delete next[name];
    else next[name] = raw;
    onChange(next);
  };
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="text-sm font-medium">{t("variables")}</legend>
      {names.map((name) => (
        <label className="grid grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)] items-center gap-2 text-xs" key={name}>
          <span className="truncate font-mono">{name}</span>
          <Input
            onChange={(e) => set(name, e.target.value)}
            placeholder={t("variableDefault", { value: text(declared[name]?.default) })}
            value={text(value[name])}
          />
        </label>
      ))}
      <div className="flex gap-2">
        <Input aria-label={t("variableKey")} onChange={(e) => setExtra(e.target.value)} value={extra} />
        <Button
          disabled={!extra.trim()}
          onClick={() => (onChange({ ...value, [extra.trim()]: "" }), setExtra(""))}
          size="sm"
          variant="outline"
        >
          {t("addVariable")}
        </Button>
      </div>
    </fieldset>
  );
}
