"use client";

import { Button, Input } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import type { ImportBlock } from "../../lib/import-infra";

/** Editable list of `{address, id}` pairs to adopt into state. */
export function ImportBlocksField({ blocks, onChange }: {
  blocks: ImportBlock[];
  onChange: (blocks: ImportBlock[]) => void;
}) {
  const t = useTranslations("stacks.importInfra");
  const edit = (index: number, patch: Partial<ImportBlock>) =>
    onChange(blocks.map((b, i) => (i === index ? { ...b, ...patch } : b)));
  return (
    <fieldset className="flex flex-col gap-2 border-0 p-0">
      <legend className="sld-label mb-1.5">{t("blocks")}</legend>
      {blocks.map((block, index) => (
        <div className="grid gap-2 sm:grid-cols-[1fr_1fr_auto]" key={index}>
          <Input aria-label={t("address")} onChange={(e) => edit(index, { address: e.target.value })} placeholder={t("address")} value={block.address} />
          <Input aria-label={t("id")} onChange={(e) => edit(index, { id: e.target.value })} placeholder={t("id")} value={block.id} />
          <Button
            aria-label={t("removeBlock", { n: index + 1 })}
            disabled={blocks.length === 1}
            onClick={() => onChange(blocks.filter((_, i) => i !== index))}
            variant="ghost"
          >
            ×
          </Button>
        </div>
      ))}
      <Button className="self-start" onClick={() => onChange([...blocks, { address: "", id: "" }])} size="sm" variant="outline">
        {t("addBlock")}
      </Button>
    </fieldset>
  );
}
