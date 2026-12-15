"use client";

import { Tabs, TabsContent, TabsList, TabsTrigger } from "@sld/ui";
import { CloudProviderIcon } from "@sld/ui/brand";
import { AccountsPanel } from "@/features/cloud-accounts/ui/accounts-panel";
import { useSearchParams } from "next/navigation";
import { useTranslations } from "@/lib/i18n-client";

const TABS = ["aws", "gcp", "azure", "kubernetes", "custom", "ssh", "vsphere"] as const;

export default function ProvidersPage() {
  const t = useTranslations("ops.providers");
  const asked = useSearchParams().get("tab");
  const first = TABS.find((key) => key === asked) ?? "aws";
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
      </div>
      <Tabs defaultValue={first}>
        <TabsList>
          {TABS.map((key) => (
            <TabsTrigger key={key} value={key}>
              <CloudProviderIcon name={t(`names.${key}`)} provider={key} showName size={18} />
            </TabsTrigger>
          ))}
        </TabsList>
        {TABS.map((key) => (
          <TabsContent className="pt-3" key={key} value={key}>
            <AccountsPanel provider={key} />
          </TabsContent>
        ))}
      </Tabs>
    </div>
  );
}
