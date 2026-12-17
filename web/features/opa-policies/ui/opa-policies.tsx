"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Badge, Button, DataTable } from "@sld/ui";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { pathKey } from "@/lib/path-id";
import { sld } from "@/lib/sld";
import { useInfiniteList } from "@/lib/use-infinite-list";
import type { OpaExample, OpaPolicy } from "../types";
import { OpaPolicyEditor } from "./opa-policy-editor";

/** The workspace's OPA policies: admission on create/update, plan gate before apply. */
export function OpaPolicies() {
  const t = useTranslations("ops.opa");
  const qc = useQueryClient();
  const slug = useWorkspaces().current?.slug;
  const base = slug ? `/api/v2/workspaces/${pathKey(slug)}` : "";
  const [editing, setEditing] = useState<OpaPolicy | "new" | null>(null);
  const policies = useInfiniteList<OpaPolicy>(["opa-policies", base], `${base}/opa-policies`, (p) => p, { enabled: Boolean(base) });
  const examples = useQuery({
    queryKey: ["opa-examples", base],
    queryFn: () => sld<OpaExample[]>(`${base}/opa-policy-examples`),
    enabled: Boolean(base),
  });
  const remove = useMutation({
    mutationFn: (p: OpaPolicy) =>
      sld(`${base}/opa-policies/${p.id}`, { method: "DELETE" }),
    onSuccess: () =>
      void qc.invalidateQueries({ queryKey: ["opa-policies", base] }),
  });
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-muted-foreground">{t("intro")}</p>
      {editing ? (
        <OpaPolicyEditor
          base={base}
          examples={examples.data ?? []}
          key={editing === "new" ? "new" : editing.id}
          onDone={() => setEditing(null)}
          policy={editing === "new" ? null : editing}
        />
      ) : (
        <div>
          <Button onClick={() => setEditing("new")} type="button">
            {t("new")}
          </Button>
        </div>
      )}
      {policies.error ? (
        <p className="text-sm text-destructive">{policies.error.message}</p>
      ) : null}
      <DataTable<OpaPolicy>
        columns={[
          {
            key: "name",
            header: t("name"),
            render: (p) => (
              <button
                className="cursor-pointer border-none bg-transparent p-0 text-left font-medium text-primary"
                onClick={() => setEditing(p)}
                type="button"
              >
                {p.name}
              </button>
            ),
          },
          { key: "version", header: t("version") },
          {
            key: "enabled",
            header: t("enabled"),
            render: (p) => (
              <Badge variant={p.enabled ? "default" : "secondary"}>
                {p.enabled ? t("on") : t("off")}
              </Badge>
            ),
          },
          { key: "updated_at", header: t("updated") },
          {
            key: "id",
            header: "",
            align: "right",
            render: (p) => (
              <Button
                aria-label={t("deleteOf", { name: p.name })}
                onClick={() => remove.mutate(p)}
                size="sm"
                type="button"
                variant="ghost"
              >
                {t("delete")}
              </Button>
            ),
          },
        ]}
        data={policies.items}
        emptyLabel={t("empty")}
        getRowKey={(p) => p.id}
        hasMore={policies.hasMore}
        onEndReached={policies.loadMore}
      />
    </div>
  );
}
