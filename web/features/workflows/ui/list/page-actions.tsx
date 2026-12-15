"use client";

import Link from "next/link";
import { Plus, Upload } from "lucide-react";
import { Button } from "@sld/ui";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useTranslations } from "@/lib/i18n-client";

/** "Importar" (secondary) and "Nuevo workflow" (primary, last): header and empty state alike. */
export function PageActions({ onImport }: { onImport: () => void }) {
  const t = useTranslations("workflowList");
  if (!usePermissions()({ permission: "workflows:write" })) return null;
  return (
    <span className="flex flex-wrap items-center justify-center gap-2">
      <Button onClick={onImport} variant="outline">
        <Upload aria-hidden size={16} />
        {t("import")}
      </Button>
      <Link className="sld-btn sld-btn-cta no-underline" href="/workflows/new">
        <Plus aria-hidden size={16} />
        {t("newWorkflow")}
      </Link>
    </span>
  );
}
