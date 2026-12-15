"use client";

import { ScopeOutputs } from "@/features/deployments/ui/scope-outputs";
import { useTranslations } from "@/lib/i18n-client";

export default function DeployOutputsPage() {
  const t = useTranslations("deploys.outputs");
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
      <ScopeOutputs />
    </div>
  );
}
