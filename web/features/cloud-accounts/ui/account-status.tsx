"use client";

import { Badge } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import type { Account } from "../lib/api";

const VARIANTS = {
  ready: "success",
  pending: "secondary",
  no_access: "destructive",
  unchecked: "outline",
} as const;

/** The check's reason code, in words; a code without a message reads as a generic one. */
export function reasonText(t: (key: string) => string, code: string): string {
  const text = t(`reasons.${code}`);
  return text.endsWith(`reasons.${code}`) ? t("reasons.unknown") : text;
}

/** The last check, in words; the reason is a fixed code the API sends. */
export function AccountStatus({ account }: { account: Account }) {
  const t = useTranslations("cloudAccounts.status");
  return (
    <span className="flex flex-wrap items-center gap-2" role="status">
      <Badge variant={VARIANTS[account.status]}>{t(account.status)}</Badge>
      {account.reason ? (
        <span className="text-xs text-muted-foreground">{t("reason", { reason: reasonText(t, account.reason) })}</span>
      ) : null}
    </span>
  );
}
