"use client";

import { CopyValue } from "@/features/shell/ui/copy-value";
import type { ReactNode } from "react";
import { DataTable, type Column } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import type { ResourceRow } from "../lib/api";
import { age, fieldText } from "../lib/format";
import { useClusterRead, useClustersApi } from "../lib/use-clusters";

type Props = {
  clusterId: string;
  kind: string;
  namespace?: string;
  actions?: (row: ResourceRow) => ReactNode;
};

/** Any kind of the catalogue as a table: name, namespace, age and its summary fields. */
export function ResourceTable({ clusterId, kind, namespace, actions }: Props) {
  const t = useTranslations("clusters");
  const api = useClustersApi();
  const { data, error, isLoading } = useClusterRead(clusterId, ["resources", kind, namespace], () =>
    api.resources(clusterId, kind, namespace),
  );
  const yesNo = (v: boolean) => (v ? t("yes") : t("no"));
  const keys = [...new Set((data?.items ?? []).flatMap((row) => Object.keys(row.fields)))];
  const columns: Column<ResourceRow>[] = [
    { key: "name", header: t("columns.name"), render: (r) => <CopyValue value={r.name} /> },
    ...(data?.items.some((r) => r.namespace) ? [{ key: "namespace", header: t("columns.namespace") }] : []),
    ...keys.map((key) => ({
      key,
      header: t(`fields.${key}`),
      render: (r: ResourceRow) => <span className="text-xs">{fieldText(r.fields[key], yesNo)}</span>,
    })),
    { key: "created", header: t("columns.age"), render: (r) => age(r.created) },
    ...(actions ? [{ key: "actions", header: t("columns.actions"), align: "right" as const, render: actions }] : []),
  ];
  return (
    <section aria-label={t(`kinds.${kind}`)} className="flex flex-col gap-2">
      <h2 className="text-sm font-semibold text-foreground">{t(`kinds.${kind}`)}</h2>
      {error ? <p className="text-sm text-destructive" role="alert">{error.message}</p> : null}
      {data && !data.installed ? <p className="text-sm text-muted-foreground">{t("notInstalled")}</p> : null}
      {isLoading || (data && !data.installed) ? null : (
        <DataTable<ResourceRow>
          columns={columns}
          data={data?.items}
          emptyLabel={t("emptyKind")}
          getRowKey={(r) => `${r.namespace ?? ""}/${r.name}`}
          hoverable
        />
      )}
      {data?.truncated ? <p className="text-xs text-muted-foreground">{t("truncated")}</p> : null}
    </section>
  );
}
