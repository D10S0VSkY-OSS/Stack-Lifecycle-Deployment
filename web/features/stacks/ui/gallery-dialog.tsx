"use client";

import { useEffect, useState } from "react";
import { Input } from "@sld/ui";
import { Dialog } from "@sld/ui/dialog";
import { useTranslations } from "@/lib/i18n-client";
import { galleryUrl, searchGallery, type GalleryFlavor, type GalleryIndex } from "../lib/gallery";

/** One flavor of the image gallery; the index (~30 KB) loads only when a dialog opens. */
export function GalleryDialog({ flavor, value, onPick, onClose }: {
  flavor: GalleryFlavor | null;
  value: string;
  onPick: (path: string) => void;
  onClose: () => void;
}) {
  const t = useTranslations("stacks.icons");
  const [index, setIndex] = useState<GalleryIndex | null>(null);
  const [query, setQuery] = useState("");
  useEffect(() => {
    if (flavor && !index) void import("../lib/gallery.json").then((m) => setIndex(m.default as GalleryIndex));
  }, [flavor, index]);
  useEffect(() => setQuery(""), [flavor]);
  const found = flavor && index ? searchGallery(index, flavor, query) : [];
  return (
    <Dialog closeLabel={t("galleryClose")} onClose={onClose} open={flavor !== null} size="wide"
      title={flavor ? t("galleryOpen", { flavor }) : ""}>
      <div className="flex flex-col gap-3">
        <Input aria-label={t("gallerySearch")} autoFocus onChange={(e) => setQuery(e.target.value)}
          placeholder={t("gallerySearch")} type="search" value={query} />
        <ul className="m-0 grid max-h-[60vh] list-none grid-cols-3 gap-2 overflow-y-auto p-0 sm:grid-cols-5 lg:grid-cols-6">
          {found.map((item) => (
            <li key={item.path}>
              <button aria-pressed={value === item.path} title={[item.category, item.label].filter(Boolean).join(" · ")}
                className="flex w-full cursor-pointer flex-col items-center gap-1 rounded-lg border border-border bg-transparent p-2 text-[11px] hover:bg-accent aria-pressed:border-primary aria-pressed:bg-accent"
                onClick={() => { onPick(item.path); onClose(); }} type="button">
                <img alt="" height={36} loading="lazy" src={galleryUrl(item.path)} width={36} />
                <span className="line-clamp-2 max-w-full text-center">{item.label}</span>
              </button>
            </li>
          ))}
        </ul>
        {index && found.length === 0 ? <p className="text-xs text-muted-foreground">{t("galleryNone")}</p> : null}
      </div>
    </Dialog>
  );
}
