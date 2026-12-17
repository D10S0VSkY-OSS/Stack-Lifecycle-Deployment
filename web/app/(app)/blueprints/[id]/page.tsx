"use client";

import { notFound } from "next/navigation";
import { use } from "react";
import { BlueprintDetail } from "@/features/blueprints/ui/blueprint-detail";
import { isPathKey } from "@/lib/path-id";

export default function BlueprintPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  if (!isPathKey(id)) notFound();
  return <BlueprintDetail name={id} />;
}
