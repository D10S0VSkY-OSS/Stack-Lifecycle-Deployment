"use client";

import { Button } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import type { NodeKind } from "../../types";
import { KIND_ICON, KIND_ORDER } from "./kinds";

/** One button per kind of step; a new step follows the selected one. */
export function StepPalette({ onAdd }: { onAdd: (kind: NodeKind) => void }) {
  const t = useTranslations("workflows");
  return (
    <div aria-label={t("addStep")} className="flex flex-wrap gap-2" role="toolbar">
      {KIND_ORDER.map((kind) => {
        const Icon = KIND_ICON[kind];
        return (
          <Button key={kind} onClick={() => onAdd(kind)} size="sm" variant="outline">
            <Icon aria-hidden size={14} /> {t(`kinds.${kind}`)}
          </Button>
        );
      })}
    </div>
  );
}
