"use client";

import { useState } from "react";
import { Button, Input } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { GALLERY_FLAVORS, galleryLabel, galleryUrl, isGalleryPath, type GalleryFlavor } from "../lib/gallery";
import { isStackIcon, searchIcons, type StackIconKey } from "../lib/icons";
import { GalleryDialog } from "./gallery-dialog";
import { IconGlyph, StackIcon } from "./stack-icon";

// Icon-only squares: the name is the tooltip and the radio's accessible label.
const TILE =
  "flex size-9 cursor-pointer items-center justify-center rounded-md border border-border " +
  "has-[:checked]:border-primary has-[:checked]:bg-accent has-[:focus-visible]:outline-2 " +
  "has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-[var(--focus)]";

function Tile({ checked, label, onPick, children }: {
  checked: boolean; label: string; onPick: () => void; children: React.ReactNode;
}) {
  return (
    <label className={TILE} title={label}>
      <input checked={checked} className="sld-visually-hidden" name="stack-icon" onChange={onPick} type="radio" />
      {children}
      <span className="sld-visually-hidden">{label}</span>
    </label>
  );
}

/** Searchable grid of the allowlisted icons; "" = automatic (cloud from the name, else engine).
 *  The original image gallery opens per flavor in a dialog; a gallery image goes to icon_path. */
export function IconPicker({ value, onChange, imagePath, onPickImage, stackName, iacType }: {
  value: string;
  onChange: (icon: string) => void;
  imagePath: string;
  onPickImage: (path: string) => void;
  stackName: string;
  iacType: string;
}) {
  const t = useTranslations("stacks.icons");
  const [query, setQuery] = useState("");
  const [flavor, setFlavor] = useState<GalleryFlavor | null>(null);
  const image = isGalleryPath(imagePath) ? imagePath : "";
  const label = (key: StackIconKey) => t(`names.${key}`);
  const found = searchIcons(query, label);
  const picked = image ? galleryLabel(image.split("/").pop() ?? "") : isStackIcon(value) ? label(value) : t("auto");
  return (
    <fieldset className="m-0 flex min-w-0 flex-col gap-2 border-0 p-0 sm:col-span-2">
      <legend className="sld-label mb-1.5">{t("legend")}</legend>
      <div className="flex flex-wrap items-center gap-3">
        <Input
          aria-label={t("search")}
          className="max-w-64"
          onChange={(e) => setQuery(e.target.value)}
          placeholder={t("search")}
          type="search"
          value={query}
        />
        <span aria-live="polite" className="text-sm text-muted-foreground">{picked}</span>
      </div>
      <div className="flex flex-wrap gap-1.5">
        <Tile checked={value === "" && !image} label={t("auto")} onPick={() => onChange("")}>
          <StackIcon size={18} stack={{ stack_name: stackName, iac_type: iacType }} />
        </Tile>
        {image ? (
          <Tile checked label={galleryLabel(image.split("/").pop() ?? "")} onPick={() => onPickImage(image)}>
            <img alt="" height={18} src={galleryUrl(image)} width={18} />
          </Tile>
        ) : null}
        {found.map((key) => (
          <Tile checked={value === key && !image} key={key} label={label(key)} onPick={() => onChange(key)}>
            <IconGlyph icon={key} size={18} />
          </Tile>
        ))}
      </div>
      {found.length === 0 ? <p className="text-xs text-muted-foreground">{t("none")}</p> : null}
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs text-muted-foreground">{t("gallery")}</span>
        {GALLERY_FLAVORS.map((f) => (
          <Button key={f} onClick={() => setFlavor(f)} size="sm" type="button" variant="outline">{f}</Button>
        ))}
      </div>
      <GalleryDialog flavor={flavor} onClose={() => setFlavor(null)} onPick={onPickImage} value={image} />
    </fieldset>
  );
}
