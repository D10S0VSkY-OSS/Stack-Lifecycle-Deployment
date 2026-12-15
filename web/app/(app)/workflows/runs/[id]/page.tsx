"use client";

import { notFound } from "next/navigation";
import { isNumericId } from "@/lib/path-id";
import { use } from "react";
import { RunDetail } from "@/features/workflows/ui/run-detail";

export default function WorkflowRunPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  // A crafted id must never reach an API path.
  if (!isNumericId(id)) notFound();
  return <RunDetail id={id} />;
}
