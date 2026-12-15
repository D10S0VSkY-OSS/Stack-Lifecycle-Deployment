"use client";

import Link from "next/link";
import { useTranslations } from "@/lib/i18n-client";
import { MODEL_NOT_CONNECTED, MODEL_UNAVAILABLE } from "../lib/use-assistant-agent";

/** Where a person manages the model the assistant answers them with. */
export const CONNECTION_PATH = "/account#model";

/** Error codes the person can fix in their connection: message and link text. */
const FIXABLE: Record<string, [message: string, link: string]> = {
  [MODEL_NOT_CONNECTED]: ["runErrorConnect", "connectModel"],
  [MODEL_UNAVAILABLE]: ["runErrorModel", "reviewModel"],
};

/** Why the last run failed, with the way to fix it when it is the person's to fix. */
export function RunError({ code, className }: { code: string; className?: string }) {
  const t = useTranslations("assistant");
  const fix = FIXABLE[code];
  if (!fix) return <p className={className} role="alert">{t("runError")}</p>;
  return (
    <p className={className} role="alert">
      {t(fix[0])} <Link href={CONNECTION_PATH}>{t(fix[1])}</Link>
    </p>
  );
}
