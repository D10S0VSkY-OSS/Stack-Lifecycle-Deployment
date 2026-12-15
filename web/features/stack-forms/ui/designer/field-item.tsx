"use client";

import { ArrowDown, ArrowUp, GripVertical } from "lucide-react";
import type { DragEvent } from "react";
import { Badge, Select } from "@sld/ui";
import { IconButton } from "@sld/ui/icon-button";
import { useTranslations } from "@/lib/i18n-client";
import type { FormField, FormSection } from "../../types";

export const DRAG_TYPE = "application/x-sld-field";

export interface FieldItemProps {
  name: string;
  field: FormField;
  sectionId: string;
  sections: FormSection[];
  selected: boolean;
  sectionTitle: (section: FormSection) => string;
  onSelect: () => void;
  onStep: (step: -1 | 1) => void;
  onMove: (sectionId: string) => void;
  onDropBefore: (dragged: string) => void;
}

const STATUS_VARIANT = { new: "warning", removed: "destructive" } as const;

/** One field of the outline: drag it, or move it with the buttons and the section picker. */
export function FieldItem(p: FieldItemProps) {
  const t = useTranslations("stackForm.designer");
  const label = p.field.label || p.name;
  const onDrop = (e: DragEvent) => {
    const dragged = e.dataTransfer.getData(DRAG_TYPE);
    if (!dragged || dragged === p.name) return;
    e.preventDefault();
    e.stopPropagation();
    p.onDropBefore(dragged);
  };
  const status = p.field.status === "ok" ? null : p.field.status;
  return (
    <li
      className="flex items-center gap-1 rounded-lg border border-border bg-card px-1 py-1 data-[selected=true]:border-primary"
      data-selected={p.selected}
      draggable
      onDragOver={(e) => e.preventDefault()}
      onDragStart={(e) => e.dataTransfer.setData(DRAG_TYPE, p.name)}
      onDrop={onDrop}
    >
      <GripVertical aria-hidden className="shrink-0 cursor-grab text-muted-foreground" size={14} />
      <button
        aria-pressed={p.selected}
        className="flex min-w-0 flex-1 cursor-pointer flex-col items-start rounded border-0 bg-transparent px-1 text-left focus-visible:outline-2"
        onClick={p.onSelect}
        type="button"
      >
        <span className="w-full truncate text-sm font-medium text-foreground">{label}</span>
        <span className="flex w-full items-center gap-1 truncate font-mono text-[11px] text-muted-foreground">
          {p.name} · {p.field.widget}
          {status ? (
            <Badge variant={STATUS_VARIANT[status]}>{status === "new" ? t("statusNew") : t("statusRemoved")}</Badge>
          ) : null}
        </span>
      </button>
      <IconButton icon={<ArrowUp aria-hidden size={14} />} label={t("moveUp", { name: label })} onClick={() => p.onStep(-1)} size="small" />
      <IconButton icon={<ArrowDown aria-hidden size={14} />} label={t("moveDown", { name: label })} onClick={() => p.onStep(1)} size="small" />
      <Select
        aria-label={t("moveTo", { name: label })}
        className="sld-select-inline max-w-28"
        onChange={(e) => p.onMove(e.target.value)}
        value={p.sectionId}
      >
        {p.sections.map((s) => <option key={s.id} value={s.id}>{p.sectionTitle(s)}</option>)}
      </Select>
    </li>
  );
}
