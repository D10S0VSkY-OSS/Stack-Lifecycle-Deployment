"use client";

import { useTranslations } from "@/lib/i18n-client";
import { ApiKeysCard } from "@/features/admin/ui/api-keys-card";
import { LinkedAccountsCard } from "@/features/admin/ui/linked-accounts-card";
import { PasswordCard } from "@/features/admin/ui/password-card";
import { SkillCard } from "@/features/admin/ui/skill-card";
import { ModelConnectionCard } from "@/features/assistant/ui/model-connection-card";

export default function AccountPage() {
  const t = useTranslations("admin.account");
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
      <PasswordCard />
      <LinkedAccountsCard />
      <ModelConnectionCard />
      <ApiKeysCard />
      <SkillCard />
    </div>
  );
}
