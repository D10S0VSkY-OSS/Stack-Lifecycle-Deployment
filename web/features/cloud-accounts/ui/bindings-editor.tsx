"use client";

import { Button, Label, Select } from "@sld/ui";
import { useEnvironments, useProjects } from "@/features/onboarding/lib/api";
import { useTranslations } from "@/lib/i18n-client";
import { ALL_PROJECTS, type Row } from "../lib/bindings";

/** Which project (or every project) and environment (or any) the account serves. */
export function BindingsEditor({ ws, rows, onChange, idPrefix }: {
  ws: string | undefined;
  rows: Row[];
  onChange: (rows: Row[]) => void;
  idPrefix: string;
}) {
  const t = useTranslations("cloudAccounts.bindings");
  const projects = useProjects(ws).data ?? [];
  const environments = useEnvironments(ws).data ?? [];
  const set = (index: number, patch: Partial<Row>) =>
    onChange(rows.map((row, i) => (i === index ? { ...row, ...patch } : row)));
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="sld-label mb-1">{t("legend")}</legend>
      <p className="text-xs text-muted-foreground">{t("hint")}</p>
      {rows.map((row, index) => (
        <div className="grid items-end gap-2 sm:grid-cols-[1fr_1fr_auto]" key={index}>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor={`${idPrefix}-p${index}`}>{t("project")}</Label>
            <Select
              id={`${idPrefix}-p${index}`}
              onChange={(e) => set(index, { project: e.target.value })}
              value={row.project}
            >
              <option value="">—</option>
              <option value={ALL_PROJECTS}>{t("allProjects")}</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </Select>
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor={`${idPrefix}-e${index}`}>{t("environment")}</Label>
            <Select
              id={`${idPrefix}-e${index}`}
              onChange={(e) => set(index, { environment: e.target.value })}
              value={row.environment}
            >
              <option value="">{t("anyEnvironment")}</option>
              {environments.map((e) => (
                <option key={e.id} value={e.id}>{e.name}</option>
              ))}
            </Select>
          </div>
          <Button
            aria-label={t("remove", { index: index + 1 })}
            onClick={() => onChange(rows.filter((_, i) => i !== index))}
            size="sm"
            variant="ghost"
          >
            {t("removeShort")}
          </Button>
        </div>
      ))}
      <Button
        className="self-start"
        onClick={() => onChange([...rows, { project: "", environment: "" }])}
        size="sm"
        variant="outline"
      >
        {t("add")}
      </Button>
    </fieldset>
  );
}
