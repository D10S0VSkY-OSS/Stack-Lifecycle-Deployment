"use client";

import { notFound } from "next/navigation";
import { isNumericId } from "@/lib/path-id";
import { use } from "react";
import { ScanDetail } from "@/features/records/ui/scan-detail";

export default function ScanDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  // A crafted id must never reach an API path.
  if (!isNumericId(id)) notFound();
  return <ScanDetail id={id} />;
}
