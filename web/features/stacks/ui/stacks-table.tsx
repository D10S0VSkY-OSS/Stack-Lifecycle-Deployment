"use client";

import Link from "next/link";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { Button, DataTable } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { shortRepo } from "../lib/git-import";
import type { StackRecord } from "../types";
import { EngineTag } from "./engine-logo";
import { StackIcon } from "./stack-icon";

function StackName({ stack }: { stack: StackRecord }) {
  return (
    <Link className="flex items-center gap-2.5 hover:underline" href={`/stacks/${String(stack.id)}`}>
      <StackIcon size={20} stack={stack} />
      <span className="font-medium">{stack.stack_name}</span>
    </Link>
  );
}

export function StacksTable({ data, onEdit, onDelete }: {
  data: StackRecord[];
  onEdit: (stack: StackRecord) => void;
  onDelete: (stack: StackRecord) => void;
}) {
  const writes = usePermissions()({ permission: "stacks:write" });
  const t = useTranslations("stacks.columns");
  const common = useTranslations("common");
  const empty = useTranslations("stacks")("empty");
  return (
    <DataTable<StackRecord>
      columns={[
        { key: "stack_name", header: t("stack"), render: (s) => <StackName stack={s} /> },
        { key: "description", header: t("description") },
        {
          key: "git_repo",
          header: t("repo"),
          render: (s) => (
            <span className="block max-w-64 truncate text-xs text-muted-foreground" title={s.git_repo}>
              {shortRepo(s.git_repo)}
              {s.project_path ? ` · ${s.project_path}` : ""}
            </span>
          ),
        },
        { key: "branch", header: t("branch"), width: "90px" },
        { key: "iac_type", header: t("iac"), render: (s) => <EngineTag iacType={s.iac_type} version={s.tf_version} /> },
        {
          key: "id",
          header: "",
          align: "right",
          render: (s) => writes ? (
            <span className="flex items-center justify-end gap-4">
              <Button onClick={() => onEdit(s)} size="sm" variant="outline">{common("edit")}</Button>
              <Button onClick={() => onDelete(s)} size="sm" variant="destructive">{common("delete")}</Button>
            </span>
          ) : null,
        },
      ]}
      data={data}
      emptyLabel={empty}
      getRowKey={(s) => s.id}
      hoverable
    />
  );
}
