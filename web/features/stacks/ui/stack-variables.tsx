"use client";

import { DataTable } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { useStackVariables } from "../lib/queries";

interface Row {
  name: string;
  type: string;
  value: string;
  description: string;
}

/** Variables the stack declares, as parsed by the API on the last git sync. */
export function StackVariablesTable({ stackName }: { stackName: string }) {
  const t = useTranslations("stacks.variables");
  const { data } = useStackVariables(stackName);
  const rows: Row[] = Object.entries(data ?? {}).map(([name, v]) => ({
    name,
    type: v.type ?? "",
    value: v.sensitive ? "••••" : v.default === undefined ? "" : JSON.stringify(v.default),
    description: v.description ?? "",
  }));
  return (
    <section>
      <h2 className="mb-2 text-sm font-semibold text-muted-foreground">{t("title")}</h2>
      <DataTable<Row>
        columns={[
          { key: "name", header: t("name"), render: (r) => <span className="font-mono text-xs">{r.name}</span> },
          { key: "type", header: t("type") },
          { key: "value", header: t("default"), render: (r) => <span className="font-mono text-xs">{r.value}</span> },
          { key: "description", header: t("description") },
        ]}
        data={rows}
        emptyLabel={t("empty")}
        getRowKey={(r) => r.name}
      />
    </section>
  );
}
