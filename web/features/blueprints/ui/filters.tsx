"use client";

import { Funnel } from "lucide-react";
import { useState } from "react";
import { Button } from "@sld/ui";
import { Dialog } from "@sld/ui/dialog";
import { useTranslations } from "@/lib/i18n-client";
import { countFilters, FACET_IDS, facetValues, NO_FILTERS, type Blueprint, type Facet, type Filters } from "../lib/catalogue";
import styles from "./blueprints.module.css";

/** The round "Filters" button and its drawer of checkboxes; each one applies at once. */
export function FiltersButton({ items, value, onChange }: {
  items: readonly Blueprint[];
  value: Filters;
  onChange: (next: Filters) => void;
}) {
  const t = useTranslations("blueprints");
  const common = useTranslations("common");
  const [open, setOpen] = useState(false);
  const count = countFilters(value);
  const toggle = (facet: Facet, option: string) =>
    onChange({
      ...value,
      [facet]: value[facet].includes(option) ? value[facet].filter((v) => v !== option) : [...value[facet], option],
    });
  return (
    <>
      <button aria-haspopup="dialog" className={styles.pill} onClick={() => setOpen(true)} type="button">
        <Funnel aria-hidden size={16} strokeWidth={1.75} />
        {t("filters")}
        {count ? <span className={styles.count}>{count}</span> : null}
      </button>
      <Dialog closeLabel={common("close")} onClose={() => setOpen(false)} open={open} size="side" title={t("filters")}>
        <div className="flex justify-end">
          <Button disabled={!count} onClick={() => onChange(NO_FILTERS)} size="sm" variant="ghost">
            {t("clearFilters")}
          </Button>
        </div>
        {FACET_IDS.map((facet) => (
          <fieldset className={styles.group} key={facet}>
            <legend>{t(`facets.${facet}`)}</legend>
            {facetValues(items, facet).map((option) => (
              <label className={styles.option} key={option}>
                <input checked={value[facet].includes(option)} onChange={() => toggle(facet, option)} type="checkbox" />
                {facet === "source" ? t(`sources.${option}`) : option}
              </label>
            ))}
          </fieldset>
        ))}
      </Dialog>
    </>
  );
}
