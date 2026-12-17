"use client";

import Link from "next/link";
import { PageHeader } from "@sld/ui/page-header";
import { Plus } from "lucide-react";
import { Suspense } from "react";
import { DashboardView } from "@/features/analytics/ui/dashboard-view";
import { CloudScope } from "@/features/deployments/ui/cloud-scope";
import { FirstStepsReminder } from "@/features/onboarding/ui/first-steps";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useTranslations } from "@/lib/i18n-client";

const DEPLOY = { permission: "deployments:write" };

export default function OverviewPage() {
  const t = useTranslations("overview");
  const td = useTranslations("deployments");
  const can = usePermissions();
  return (
    <div className="flex flex-col gap-5">
      <PageHeader
        actions={
          <>
            <Link className="sld-btn sld-btn-outline no-underline" href="/deploys">
              {t("viewAll")}
            </Link>
            {can(DEPLOY) ? (
              <Link className="sld-btn sld-btn-cta no-underline" href="/deploys/new">
                <Plus aria-hidden size={16} />
                {td("new")}
              </Link>
            ) : null}
          </>
        }
        description={t("subtitle")}
        title={t("title")}
      />
      <FirstStepsReminder />
      <Suspense>
        <CloudScope />
      </Suspense>
      {/* `?board=` is read on the client: the boundary keeps the page prerenderable. */}
      <Suspense>
        <DashboardView />
      </Suspense>
    </div>
  );
}
