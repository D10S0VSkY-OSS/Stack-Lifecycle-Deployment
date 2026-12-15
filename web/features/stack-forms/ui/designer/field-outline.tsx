"use client";

import { Plus, Trash2 } from "lucide-react";
import type { DragEvent } from "react";
import { Button, Input } from "@sld/ui";
import { IconButton } from "@sld/ui/icon-button";
import { useTranslations } from "@/lib/i18n-client";
import type { FormField, FormSection, StackFormSchema } from "../../types";
import { addSection, placeField, removeSection, renameSection, stepField, UNASSIGNED } from "../../lib/designer";
import { useSectionTitle } from "../schema-form";
import { DRAG_TYPE, FieldItem } from "./field-item";

export interface FieldOutlineProps {
  form: StackFormSchema;
  selected: string | null;
  onSelect: (name: string) => void;
  onChange: (form: StackFormSchema) => void;
}

/** Sections and their fields, in deploy-form order. Drag and drop, or keyboard buttons. */
export function FieldOutline({ form, selected, onSelect, onChange }: FieldOutlineProps) {
  const t = useTranslations("stackForm");
  const sectionTitle = useSectionTitle();
  const dropAtEnd = (sectionId: string) => (e: DragEvent) => {
    const dragged = e.dataTransfer.getData(DRAG_TYPE);
    if (!dragged) return;
    e.preventDefault();
    onChange(placeField(form, dragged, sectionId));
  };
  const item = (section: FormSection, name: string, index: number) => (
    <FieldItem
      field={form.fields[name] as FormField}
      key={name}
      name={name}
      onDropBefore={(dragged) => onChange(placeField(form, dragged, section.id, dropIndex(section, dragged, index)))}
      onMove={(target) => onChange(placeField(form, name, target))}
      onSelect={() => onSelect(name)}
      onStep={(step) => onChange(stepField(form, name, step))}
      sectionId={section.id}
      sectionTitle={sectionTitle}
      sections={form.sections}
      selected={selected === name}
    />
  );
  return (
    <div className="flex flex-col gap-4">
      <p className="text-xs text-muted-foreground">{t("designer.dragHint")}</p>
      {form.sections.map((section) => (
        <section className="flex flex-col gap-2" key={section.id}>
          <div className="flex items-center gap-1">
            <Input
              aria-label={t("designer.sectionTitle")}
              className="h-8 font-semibold"
              onChange={(e) => onChange(renameSection(form, section.id, e.target.value))}
              value={sectionTitle(section)}
            />
            {section.id !== UNASSIGNED ? (
              <IconButton
                icon={<Trash2 aria-hidden size={14} />}
                label={t("designer.removeSection", { title: sectionTitle(section) })}
                onClick={() => onChange(removeSection(form, section.id, t("sections.unassigned")))}
                size="small"
              />
            ) : null}
          </div>
          <ol
            className="flex min-h-10 flex-col gap-1 rounded-lg border border-dashed border-border p-1"
            onDragOver={(e) => e.preventDefault()}
            onDrop={dropAtEnd(section.id)}
          >
            {section.fields.map((name, index) => item(section, name, index))}
          </ol>
        </section>
      ))}
      <div>
        <Button onClick={() => onChange(addSection(form, t("designer.newSection")))} size="sm" type="button" variant="outline">
          <Plus aria-hidden size={14} />
          {t("designer.addSection")}
        </Button>
      </div>
    </div>
  );
}

/** Dropping on an item puts the dragged field before it; moving down the
 *  same list removes it first, so the target index shifts by one. */
function dropIndex(section: FormSection, dragged: string, index: number): number {
  const from = section.fields.indexOf(dragged);
  return from !== -1 && from < index ? index - 1 : index;
}
