"use client";

import { useQuery } from "@tanstack/react-query";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { platformApi } from "@/features/admin/lib/platform-api";
import { useTranslations } from "@/lib/i18n-client";
import { PendingUsers } from "@/features/admin/ui/pending-users";

export default function PendingUsersPage() {
  const t = useTranslations("admin.pending");
  const { data, isLoading } = useQuery({
    queryKey: ["users", "pending"],
    queryFn: platformApi.pendingUsers,
  });
  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-xl font-bold text-foreground">{t("title")}</h1>
      <p className="text-sm text-muted-foreground">{t("intro")}</p>
      {isLoading ? <BrandSpinner size={40} /> : <PendingUsers users={data ?? []} />}
    </div>
  );
}
