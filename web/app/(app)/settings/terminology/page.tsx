"use client";

import { SettingsTabs } from "@/features/admin/ui/settings-tabs";
import { TerminologySettings } from "@/features/workspaces/ui/terminology-settings";
import { useTranslations } from "@/lib/i18n-client";

export default function TerminologyPage() {
  const t = useTranslations("admin.settings");
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
      <SettingsTabs active="terminology" />
      <TerminologySettings />
    </div>
  );
}
