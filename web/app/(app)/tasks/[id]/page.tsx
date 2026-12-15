"use client";

import { notFound } from "next/navigation";
import { isPathKey } from "@/lib/path-id";
import { use } from "react";
import { TaskOutput } from "@/features/records/ui/task-output";

export default function TaskOutputPage({ params }: { params: Promise<{ id: string }> }) {
  const id = decodeURIComponent(use(params).id);
  // A crafted id must never reach an API path.
  if (!isPathKey(id)) notFound();
  return <TaskOutput id={id} />;
}
