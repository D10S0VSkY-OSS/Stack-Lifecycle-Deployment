"use client";

import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { NewDeployForm } from "@/features/deployments/ui/new-deploy-form";
import { useTranslations } from "@/lib/i18n-client";

/** New deployment; ?from=<id> clones another one, ?stack=<name> preselects the stack. */
function NewDeploy() {
  const t = useTranslations("deploys");
  const params = useSearchParams();
  const fromId = params.get("from");
  return (
    <div className="flex max-w-3xl flex-col gap-4">
      <h1 className="text-xl font-bold text-foreground">
        {fromId ? t("new.cloneTitle", { id: fromId }) : t("new.title")}
      </h1>
      <NewDeployForm fromId={fromId} stack={params.get("stack")} />
    </div>
  );
}

export default function NewDeployPage() {
  // useSearchParams needs a Suspense boundary during prerender.
  return (
    <Suspense
      fallback={
        <div className="flex h-64 items-center justify-center">
          <BrandSpinner size={40} />
        </div>
      }
    >
      <NewDeploy />
    </Suspense>
  );
}
