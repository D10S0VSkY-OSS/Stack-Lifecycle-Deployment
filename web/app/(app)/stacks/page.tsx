"use client";

import Link from "next/link";
import { Plus } from "lucide-react";
import { useState } from "react";
import { Button } from "@sld/ui";
import { HubTabs } from "@/features/shell/ui/hub-tabs";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { exportCsv } from "@/lib/csv";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useTranslations } from "@/lib/i18n-client";
import { useCreateStack, useStacks, useUpdateStack } from "@/features/stacks/lib/queries";
import { EMPTY_FORM, formFromStack } from "@/features/stacks/lib/stack-payload";
import { DeleteStackDialog } from "@/features/stacks/ui/delete-stack-dialog";
import { StackFormCard } from "@/features/stacks/ui/stack-form";
import { StacksTable } from "@/features/stacks/ui/stacks-table";
import type { StackRecord } from "@/features/stacks/types";

const STACK_FIELDS = [
  "stack_name",
  "iac_type",
  "branch",
  "tf_version",
  "squad_access",
  "description",
];

function StacksHeader({ data, onNew }: { data: StackRecord[] | undefined; onNew?: () => void }) {
  const t = useTranslations("stacks");
  const common = useTranslations("common");
  const writes = usePermissions()({ permission: "stacks:write" });
  return (
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
      <div className="flex items-center gap-2">
        <Button onClick={() => exportCsv("stacks.csv", data ?? [])} variant="outline">
          {common("exportCsv")}
        </Button>
        {writes ? (
          <Link className="sld-btn sld-btn-outline" href="/stacks/import">
            {t("importGit")}
          </Link>
        ) : null}
        {onNew && writes ? (
          <Button onClick={onNew} variant="cta">
            <Plus aria-hidden size={16} />
            {t("new")}
          </Button>
        ) : null}
      </div>
    </div>
  );
}

export default function StacksPage() {
  const t = useTranslations("stacks");
  const { data, isLoading } = useStacks();
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<StackRecord | null>(null);
  const [deleting, setDeleting] = useState<string | null>(null);
  const create = useCreateStack(() => setCreating(false));
  const patch = useUpdateStack(() => setEditing(null));

  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <BrandSpinner size={40} />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <StacksHeader
        data={data}
        onNew={!creating && !editing ? () => setCreating(true) : undefined}
      />
      <HubTabs active="stacks" hub="stacks" />
      {creating ? (
        <StackFormCard
          error={create.error}
          initial={EMPTY_FORM}
          onCancel={() => setCreating(false)}
          onSubmit={(payload) => create.mutate(payload)}
          pending={create.isPending}
          submitLabel={t("register")}
          title={t("new")}
        />
      ) : null}
      {editing ? (
        <StackFormCard
          error={patch.error}
          initial={formFromStack(editing)}
          key={editing.id}
          onCancel={() => setEditing(null)}
          onSubmit={(payload) => patch.mutate({ id: editing.id, payload })}
          pending={patch.isPending}
          submitLabel={t("saveChanges")}
          title={t("editTitle", { name: editing.stack_name })}
        />
      ) : null}
      <StacksTable
        data={data ?? []}
        onDelete={(s) => setDeleting(s.stack_name)}
        onEdit={(s) => {
          setEditing(s);
          setCreating(false);
        }}
      />
      <DeleteStackDialog name={deleting} onClose={() => setDeleting(null)} />
    </div>
  );
}
