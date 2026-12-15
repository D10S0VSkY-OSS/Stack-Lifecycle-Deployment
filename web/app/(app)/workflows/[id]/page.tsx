import { notFound } from "next/navigation";
import { isNumericId } from "@/lib/path-id";
import { WorkflowEditor } from "@/features/workflows/ui/builder/workflow-editor";

export default async function EditWorkflowPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  // A crafted id must never reach an API path.
  if (!isNumericId(id)) notFound();
  return <WorkflowEditor id={id} />;
}
