"use client";

import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { dashboardsApi } from "../api";

/** The dashboards client of the active workspace; a new board is named in the UI language. */
export function useDashboardsApi() {
  const t = useTranslations("analytics.boards");
  return dashboardsApi(useWorkspaces().current?.slug ?? "", t("defaultName"));
}
