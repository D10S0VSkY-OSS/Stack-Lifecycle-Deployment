"use client";

import { CloudCards } from "@/features/onboarding/ui/cloud-cards";
import { OnboardingFrame } from "@/features/onboarding/ui/onboarding-frame";
import { useTranslations } from "@/lib/i18n-client";

export default function OnboardingCloudPage() {
  const t = useTranslations("onboarding.cloud");
  return (
    <OnboardingFrame intro={t("intro")} step={3} title={t("title")} wide>
      <CloudCards />
    </OnboardingFrame>
  );
}
