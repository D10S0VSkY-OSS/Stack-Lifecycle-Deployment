"use client";

import { Tabs } from "@sld/ui/tabs";
import { HubTabs } from "@/features/shell/ui/hub-tabs";
import { Incoming } from "@/features/webhooks/ui/incoming";
import { Outgoing } from "@/features/webhooks/ui/outgoing";
import { useTranslations } from "@/lib/i18n-client";

export default function WebhooksPage() {
  const t = useTranslations("webhooks");
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
      <HubTabs active="webhooks" hub="integrations" />
      <Tabs
        items={[
          { id: "out", label: t("out.tab"), content: <Outgoing /> },
          { id: "in", label: t("in.tab"), content: <Incoming /> },
        ]}
        label={t("title")}
      />
    </div>
  );
}
