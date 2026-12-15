"use client";

import { notFound } from "next/navigation";
import { isNumericId } from "@/lib/path-id";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { use, useState } from "react";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { useTranslations } from "@/lib/i18n-client";
import { useStack, useUpdateStack } from "@/features/stacks/lib/queries";
import { formFromStack } from "@/features/stacks/lib/stack-payload";
import { DeleteStackDialog } from "@/features/stacks/ui/delete-stack-dialog";
import { StackActions } from "@/features/stacks/ui/stack-actions";
import { StackFormCard } from "@/features/stacks/ui/stack-form";
import { StackReadme } from "@/features/stacks/ui/stack-readme";
import { StackSummary } from "@/features/stacks/ui/stack-summary";
import { StackVariablesTable } from "@/features/stacks/ui/stack-variables";
import { StackFormPanel } from "@/features/stack-forms/ui/designer/stack-form-panel";

export default function StackDetailsPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  // A crafted id must never reach an API path.
  if (!isNumericId(id)) notFound();
  const t = useTranslations("stacks");
  const router = useRouter();
  const { data: stack, isLoading } = useStack(id);
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const patch = useUpdateStack(() => setEditing(false));

  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <BrandSpinner size={40} />
      </div>
    );
  }
  if (!stack) return <p className="text-muted-foreground">{t("notFound")}</p>;

  return (
    <div className="flex flex-col gap-4">
      <Link className="text-sm text-muted-foreground hover:underline" href="/stacks">← {t("backToList")}</Link>
      <h1 className="text-xl font-bold text-foreground">{stack.stack_name}</h1>
      <StackActions onDelete={() => setDeleting(true)} onEdit={() => setEditing(true)} stack={stack} />
      {/* While editing, the form takes the place of the detail so the page never doubles. */}
      {editing ? (
        <StackFormCard
          error={patch.error}
          initial={formFromStack(stack)}
          onCancel={() => setEditing(false)}
          onSubmit={(payload) => patch.mutate({ id: stack.id, payload })}
          pending={patch.isPending}
          submitLabel={t("saveChanges")}
          title={t("editTitle", { name: stack.stack_name })}
        />
      ) : (
        <>
          <StackSummary stack={stack} />
          <StackVariablesTable stackName={stack.stack_name} />
          <StackFormPanel stackId={stack.id} />
          <StackReadme stackId={stack.id} />
        </>
      )}
      <DeleteStackDialog
        name={deleting ? stack.stack_name : null}
        onClose={() => setDeleting(false)}
        onDeleted={() => router.push("/stacks")}
      />
    </div>
  );
}
