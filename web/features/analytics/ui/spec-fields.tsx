"use client";

import { Input, Label, Select } from "@sld/ui";
import { useId, type ReactNode } from "react";
import { useTranslations } from "@/lib/i18n-client";
import type { ChartSpec } from "../contracts";
import { ColorField } from "./color-field";
import { DIMENSIONS, fitShape, GRAINS, METRICS, PERIODS, TYPES } from "../lib/chart-rules";

type Props = { draft: ChartSpec; onChange: (next: ChartSpec) => void; placeholder?: string };
type Query = Record<string, unknown>;

/** The query's choice fields: key, message group, choices, and whether it may be empty. */
const CHOICES: [string, string, (query: Query) => readonly string[], boolean][] = [
  ["metric", "metrics", () => METRICS, false],
  ["dimension", "dimensions", (query) => DIMENSIONS[String(query.metric)] ?? [], true],
  ["grain", "grains", () => GRAINS, true],
  ["period", "periods", () => PERIODS, false],
];

function Field({ label, children }: { label: string; children: (id: string) => ReactNode }) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1">
      <Label htmlFor={id}>{label}</Label>
      {children(id)}
    </div>
  );
}

/** Title, type and the question a chart asks; every change keeps a shape the API takes. */
export function SpecFields({ draft, onChange, placeholder }: Props) {
  const t = useTranslations("analytics.spec");
  const query = draft.query as Query;
  const set = (patch: Partial<ChartSpec>) => onChange(fitShape({ ...draft, ...patch }));
  const setQuery = (patch: Query) => set({ query: { ...draft.query, ...patch } });
  const setColor = (color: string | undefined) => {
    const { color: _old, ...rest } = draft.options;
    set({ options: color ? { ...rest, color } : rest });
  };
  const options = (group: string, values: readonly string[]) =>
    values.map((value) => (
      <option key={value} value={value}>
        {t(`${group}.${value}`)}
      </option>
    ));
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <Field label={t("title")}>
        {(id) => (
          <Input
            id={id}
            maxLength={120}
            value={draft.title}
            placeholder={placeholder}
            onChange={(e) => set({ title: e.target.value })}
          />
        )}
      </Field>
      <Field label={t("type")}>
        {(id) => (
          <Select
            id={id}
            value={draft.type}
            onChange={(e) => set({ type: e.target.value as ChartSpec["type"] })}
          >
            {options("types", TYPES)}
          </Select>
        )}
      </Field>
      {CHOICES.map(([key, group, values, optional]) => (
        <Field key={key} label={t(key)}>
          {(id) => (
            <Select
              id={id}
              value={String(query[key] ?? "")}
              onChange={(e) => setQuery({ [key]: e.target.value || null })}
            >
              {optional && <option value="">{t("none")}</option>}
              {options(group, values(query))}
            </Select>
          )}
        </Field>
      ))}
      <Field label={t("limit")}>
        {(id) => (
          <Input
            id={id}
            type="number"
            min={1}
            max={50}
            value={Number(query.limit ?? 10)}
            onChange={(e) => setQuery({ limit: Number(e.target.value) })}
          />
        )}
      </Field>
      <ColorField value={draft.options.color} onChange={setColor} />
    </div>
  );
}
