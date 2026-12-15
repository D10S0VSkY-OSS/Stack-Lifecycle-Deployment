"use client";

import { notFound } from "next/navigation";
import { isNumericId } from "@/lib/path-id";
import { Suspense, use } from "react";
import { DeployDetail } from "@/features/deployments/ui/deploy-detail";

export default function DeployDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  // A crafted id must never reach an API path.
  if (!isNumericId(id)) notFound();
  // The detail reads `?panel=` from the URL.
  return (
    <Suspense>
      <DeployDetail id={id} />
    </Suspense>
  );
}
