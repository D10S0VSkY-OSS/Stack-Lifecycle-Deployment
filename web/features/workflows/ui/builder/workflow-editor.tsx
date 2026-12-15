"use client";

import { useWorkflowsApi } from "../../lib/use-workflows-api";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { useStacks } from "@/features/stacks/lib/queries";
import { useTranslations } from "@/lib/i18n-client";
import { WORKFLOWS_KEY } from "../../lib/queries";
import { TEMPLATES, type TemplateId } from "../../lib/templates";
import type { WorkflowDef } from "../../types";
import { EditorBody, type EditorDraft } from "./editor-body";

const DEFAULT_STEPS = { deploy_dev: { stack_name: "", environment: "dev" } };

function draftFrom(existing: WorkflowDef | undefined, template: TemplateId | undefined, stacks: string[]): EditorDraft {
  if (existing) {
    return {
      id: existing.id,
      name: existing.name,
      squad: existing.squad,
      description: existing.description ?? "",
      steps: existing.definition.environments ?? {},
    };
  }
  const steps = template && TEMPLATES[template] ? TEMPLATES[template](stacks) : DEFAULT_STEPS;
  return { name: "", squad: "", description: "", steps };
}

/** Loads the workflow (or a template) and opens the no-code builder on it. */
export function WorkflowEditor({ id, template }: { id?: string; template?: TemplateId }) {
  const workflowsApi = useWorkflowsApi();
  const t = useTranslations("workflows");
  const workflows = useQuery({ queryKey: WORKFLOWS_KEY, queryFn: workflowsApi.list, enabled: Boolean(id) });
  const stacks = useStacks();
  if (stacks.isLoading || workflows.isLoading) {
    return <div className="flex h-64 items-center justify-center"><BrandSpinner size={40} /></div>;
  }
  const existing = id ? workflows.data?.find((w) => String(w.id) === id) : undefined;
  if (id && !existing) return <p className="text-muted-foreground">{t("notFound")}</p>;
  const names = (stacks.data ?? []).map((s) => s.stack_name);
  return (
    <div className="flex flex-col gap-4">
      <Link className="text-sm text-primary no-underline hover:underline" href="/workflows">← {t("back")}</Link>
      <EditorBody initial={draftFrom(existing, template, names)} key={existing?.id ?? template ?? "new"} />
    </div>
  );
}
