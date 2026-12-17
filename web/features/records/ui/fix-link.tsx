"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useGovernance } from "@/features/ops/lib/use-governance";
import { templateFor } from "@/features/ops/lib/rules";
import { useTranslations } from "@/lib/i18n-client";

/** Leads a finding to the rule that fixes it; nothing when no rule does. */
export function FixLink({ account, checkId }: { account: string; checkId: string | undefined }) {
  const t = useTranslations("rules");
  const { ws, api } = useGovernance();
  const { data } = useQuery({
    queryKey: ["policy-templates", ws],
    queryFn: () => api.templates(),
    enabled: Boolean(ws),
  });
  const template = templateFor(data ?? [], checkId);
  if (!template?.fix) return null;
  const page = template.category === "cost" ? "/finops/policies" : "/policies";
  const query = new URLSearchParams({ account, rule: template.key });
  return <Link className="sld-btn sld-btn-outline sld-btn-sm" href={`${page}?${query.toString()}`}>{t("fixFinding")}</Link>;
}
