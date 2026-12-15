"use client";

import { FirstProjectForm } from "@/features/onboarding/ui/first-project-form";
import { OnboardingFrame } from "@/features/onboarding/ui/onboarding-frame";
import { ProjectTermSource } from "@/features/workspaces/ui/project-term-source";
import { useTranslations } from "@/lib/i18n-client";

export default function OnboardingProjectPage() {
  return (
    <ProjectTermSource>
      <ProjectStep />
    </ProjectTermSource>
  );
}

function ProjectStep() {
  const t = useTranslations("onboarding.project");
  return (
    <OnboardingFrame intro={t("intro")} step={2} title={t("title")}>
      <FirstProjectForm />
    </OnboardingFrame>
  );
}
