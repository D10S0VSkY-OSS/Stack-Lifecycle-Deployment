"use client";

import { useQuery } from "@tanstack/react-query";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { platformApi } from "@/features/admin/lib/platform-api";
import { useTranslations } from "@/lib/i18n-client";
import { SettingsForm } from "@/features/admin/ui/settings-form";
import { SettingsTabs } from "@/features/admin/ui/settings-tabs";

export default function SettingsPage() {
  const t = useTranslations("admin.settings");
  const { data, isLoading } = useQuery({
    queryKey: ["settings"],
    queryFn: platformApi.settings,
  });
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
      <SettingsTabs active="general" />
      <p className="text-sm text-muted-foreground">{t("intro")}</p>
      {isLoading ? (
        <div className="flex h-64 items-center justify-center">
          <BrandSpinner size={40} />
        </div>
      ) : (
        // Remount after a save refetch so secret fields clear again.
        <SettingsForm catalog={data ?? []} key={JSON.stringify(data?.map((i) => [i.key, i.value, i.has_value]))} />
      )}
    </div>
  );
}
