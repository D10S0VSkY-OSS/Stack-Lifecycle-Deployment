"use client";

import { Badge, DataTable, Input } from "@sld/ui";
import { ENGINE_NAMES, EngineMark } from "@sld/ui/engine-badge";
import { Listbox } from "@sld/ui/listbox";
import { useTranslations } from "@/lib/i18n-client";
import { IAC_TYPES } from "../../lib/engine-options";
import type { ImportRow } from "../../lib/git-import";

const ENGINE_OPTIONS = IAC_TYPES.map((type) => ({
  value: type,
  label: ENGINE_NAMES[type],
  icon: <EngineMark engine={type} size={16} />,
}));

export type RowStatus = { ok: boolean; detail?: string };

export function ImportRowsTable({ rows, setRows, status }: {
  rows: ImportRow[];
  setRows: (update: (rows: ImportRow[]) => ImportRow[]) => void;
  status: Record<string, RowStatus>;
}) {
  const t = useTranslations("stacks.git");
  const edit = (path: string, patch: Partial<ImportRow>) =>
    setRows((rs) => rs.map((r) => (r.path === path ? { ...r, ...patch } : r)));
  const allSelected = rows.every((r) => r.selected);
  return (
    <DataTable<ImportRow>
      columns={[
        {
          key: "selected",
          header: <input aria-label={t("selectAll")} checked={allSelected} onChange={(e) => setRows((rs) => rs.map((r) => ({ ...r, selected: e.target.checked })))} type="checkbox" />,
          width: "32px",
          render: (r) => <input aria-label={t("select", { path: r.path || "(root)" })} checked={r.selected} onChange={(e) => edit(r.path, { selected: e.target.checked })} type="checkbox" />,
        },
        { key: "stack_name", header: t("name"), render: (r) => <Input aria-label={t("name")} onChange={(e) => edit(r.path, { stack_name: e.target.value })} value={r.stack_name} /> },
        { key: "path", header: t("path"), render: (r) => <code>{r.path || "(root)"}</code> },
        {
          key: "iac_type",
          header: t("iac"),
          render: (r) => (
            <Listbox
              id={`git-iac-${r.path || "root"}`}
              label={t("iac")}
              onChange={(iac_type) => edit(r.path, { iac_type })}
              options={ENGINE_OPTIONS}
              value={r.iac_type}
            />
          ),
        },
        { key: "status", header: t("status"), render: (r) => <StatusBadge status={status[r.path]} /> },
      ]}
      data={rows}
      getRowKey={(r) => r.path}
    />
  );
}

function StatusBadge({ status }: { status: RowStatus | undefined }) {
  const t = useTranslations("stacks.git");
  if (!status) return null;
  return status.ok ? <Badge>{t("registered")}</Badge> : <Badge title={status.detail} variant="destructive">{t("failed")}: {status.detail}</Badge>;
}
