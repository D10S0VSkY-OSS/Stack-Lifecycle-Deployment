import { TEMPLATES, type TemplateId } from "@/features/workflows/lib/templates";
import { WorkflowEditor } from "@/features/workflows/ui/builder/workflow-editor";

export default async function NewWorkflowPage({ searchParams }: { searchParams: Promise<{ template?: string }> }) {
  const { template } = await searchParams;
  const known = template && Object.hasOwn(TEMPLATES, template) ? (template as TemplateId) : undefined;
  return <WorkflowEditor template={known} />;
}
