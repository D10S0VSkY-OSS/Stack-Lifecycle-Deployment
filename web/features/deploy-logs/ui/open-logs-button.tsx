"use client";

import { IconButton } from "@sld/ui/icon-button";
import { ScrollText } from "lucide-react";
import { useTranslations } from "@/lib/i18n-client";
import { useLogsPanel } from "./logs-context";

/** Opens the live log of one deployment in the right-hand panel. */
export function OpenLogsButton({ deployId, name }: { deployId: number; name: string }) {
  const t = useTranslations("logs");
  const logs = useLogsPanel();
  if (!logs) return null;
  return (
    <IconButton
      label={t("open", { name })}
      icon={<ScrollText size={16} />}
      size="small"
      aria-controls="logs-panel"
      onClick={() => logs.show({ id: deployId, name })}
    />
  );
}
