"use client";

import { notFound } from "next/navigation";
import { isNumericId } from "@/lib/path-id";
import Link from "next/link";
import { use } from "react";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { useTranslations } from "@/lib/i18n-client";
import { useStack } from "@/features/stacks/lib/queries";
import { ImportInfraFormCard } from "@/features/stacks/ui/import-infra/import-infra-form";

export default function ImportInfraPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  // A crafted id must never reach an API path.
  if (!isNumericId(id)) notFound();
  const t = useTranslations("stacks");
  const { data: stack, isLoading } = useStack(id);
  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <BrandSpinner size={40} />
      </div>
    );
  }
  if (!stack) return <p className="text-muted-foreground">{t("notFound")}</p>;
  return (
    <div className="flex max-w-3xl flex-col gap-4">
      <Link className="text-sm text-muted-foreground hover:underline" href={`/stacks/${id}`}>← {stack.stack_name}</Link>
      <h1 className="text-xl font-bold text-foreground">{t("importInfra.title", { name: stack.stack_name })}</h1>
      <p className="text-sm text-muted-foreground">{t("importInfra.intro")}</p>
      <ImportInfraFormCard stack={stack} />
    </div>
  );
}
