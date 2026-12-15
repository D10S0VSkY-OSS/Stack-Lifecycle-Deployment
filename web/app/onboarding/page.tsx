"use client";

import { CreateWorkspaceForm } from "@/features/onboarding/ui/create-workspace-form";
import { OnboardingFrame } from "@/features/onboarding/ui/onboarding-frame";
import { useTranslations } from "@/lib/i18n-client";

export default function OnboardingWorkspacePage() {
  const t = useTranslations("onboarding.workspace");
  return (
    <OnboardingFrame intro={t("intro")} step={1} title={t("title")}>
      <CreateWorkspaceForm />
    </OnboardingFrame>
  );
}
