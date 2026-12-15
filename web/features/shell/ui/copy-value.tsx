"use client";

import type { ReactNode } from "react";
import { CopyText } from "@sld/ui/copy-text";
import { useTranslations } from "@/lib/i18n-client";

/** CopyText with the app's words: one way to copy a value everywhere. */
export function CopyValue({ value, children }: { value: string | null | undefined; children?: ReactNode }) {
  const t = useTranslations("common");
  if (!value) return <>{children ?? "—"}</>;
  return <CopyText copiedLabel={t("copied")} label={t("copy")} value={value}>{children}</CopyText>;
}
