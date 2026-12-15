"use client";

import { CopyValue } from "@/features/shell/ui/copy-value";
import Link from "next/link";
import { Badge, DataTable } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import type { RunDeployment } from "../lib/run-summary";
import { RUN_VARIANT, type RunNode } from "../types";

function DeployCell({ node, deploys }: { node: RunNode; deploys: RunDeployment[] }) {
  if (!node.deploy_id) return <span className="text-muted-foreground">—</span>;
  const deploy = deploys.find((d) => d.id === node.deploy_id);
  return (
    <span className="flex flex-col">
      <Link className="text-primary no-underline hover:underline" href={`/deploys/${String(node.deploy_id)}`}>
        {deploy ? `${deploy.name} · ${deploy.environment}` : `#${String(node.deploy_id)}`}
      </Link>
      {node.task_id ? (
        <CopyValue value={node.task_id}>
          <Link className="font-mono text-xs text-muted-foreground" href={`/tasks/${node.task_id}`}>
            {node.task_id.slice(0, 8)}
          </Link>
        </CopyValue>
      ) : null}
    </span>
  );
}

/** The run's nodes with status, dependencies, deployment, outputs and errors. */
export function RunNodesTable({ nodes, deploys }: { nodes: RunNode[]; deploys: RunDeployment[] }) {
  const t = useTranslations("workflows");
  return (
    <DataTable<RunNode>
      columns={[
        { key: "key", header: t("node"), render: (n) => <span className="font-mono">{n.name ?? n.key}</span> },
        { key: "status", header: t("status"), render: (n) => <Badge variant={RUN_VARIANT[n.status] ?? "secondary"}>{n.status}</Badge> },
        { key: "needs", header: t("needs"), render: (n) => n.needs.join(", ") || "—" },
        { key: "deploy_id", header: t("deployment"), render: (n) => <DeployCell deploys={deploys} node={n} /> },
        {
          key: "outputs",
          header: t("outputs"),
          render: (n) =>
            n.error ? <span className="text-destructive">{n.error}</span> : (
              <span className="font-mono text-xs">{n.outputs ? Object.keys(n.outputs).join(", ") : "—"}</span>
            ),
        },
      ]}
      data={nodes}
      emptyLabel={t("noDeployments")}
      getRowKey={(n) => n.key}
    />
  );
}
