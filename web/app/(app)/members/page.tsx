"use client";

import { HubTabs } from "@/features/shell/ui/hub-tabs";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { AssistantCredentialPanel } from "@/features/members/ui/assistant-credential-panel";
import { MembersPanel } from "@/features/members/ui/members-panel";
import { RolesPanel } from "@/features/members/ui/roles-panel";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";

export default function MembersPage() {
  const t = useTranslations("members");
  const ws = useWorkspaces().current?.slug;
  if (!ws) return <BrandSpinner size={40} />;
  return (
    <div className="flex flex-col gap-4">
      <div>
        <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
        <p className="text-sm text-muted-foreground">{t("intro")}</p>
      </div>
      <HubTabs active="members" hub="admin" />
      <Tabs defaultValue="members">
        <TabsList>
          <TabsTrigger value="members">{t("tabs.members")}</TabsTrigger>
          <TabsTrigger value="roles">{t("tabs.roles")}</TabsTrigger>
          <TabsTrigger value="assistant">{t("tabs.assistant")}</TabsTrigger>
        </TabsList>
        <TabsContent className="pt-3" value="members">
          <MembersPanel ws={ws} />
        </TabsContent>
        <TabsContent className="pt-3" value="roles">
          <RolesPanel ws={ws} />
        </TabsContent>
        <TabsContent className="pt-3" value="assistant">
          <AssistantCredentialPanel ws={ws} />
        </TabsContent>
      </Tabs>
    </div>
  );
}
