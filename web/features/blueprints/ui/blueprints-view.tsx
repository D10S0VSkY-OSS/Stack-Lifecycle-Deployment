"use client";

import { SearchX } from "lucide-react";
import { useState } from "react";
import { EmptyState } from "@sld/ui/empty-state";
import { SearchField } from "@sld/ui/search-field";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { HubTabs } from "@/features/shell/ui/hub-tabs";
import { useTranslations } from "@/lib/i18n-client";
import { NO_FILTERS, search } from "../lib/catalogue";
import { useCatalogue } from "../lib/use-catalogue";
import { BlueprintCard } from "./blueprint-card";
import styles from "./blueprints.module.css";
import { FiltersButton } from "./filters";

export function BlueprintsView() {
  const t = useTranslations("blueprints");
  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState(NO_FILTERS);
  const { items, isLoading, error } = useCatalogue();
  const shown = search(items, query, filters);

  return (
    <div className={styles.page}>
      <HubTabs active="blueprints" hub="stacks" />
      <header className={styles.head}>
        <div className={styles.intro}>
          <h1 className={styles.title}>{t("title")}</h1>
          <p className={styles.lead}>{t("description")}</p>
        </div>
        <div className={styles.tools}>
          <SearchField
            label={t("search")}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={`${t("search")}…`}
            value={query}
          />
          <FiltersButton items={items} onChange={setFilters} value={filters} />
        </div>
      </header>
      {error ? <p className={styles.error} role="alert">{String(error)}</p> : null}
      {isLoading ? (
        <div className="flex h-40 items-center justify-center"><BrandSpinner size={40} /></div>
      ) : shown.length ? (
        <ul className={styles.grid}>
          {shown.map((item) => <BlueprintCard item={item} key={`${item.source}:${item.name}`} />)}
        </ul>
      ) : (
        <EmptyState icon={<SearchX size={28} />} text={t("emptyText")} title={t("emptyTitle")} />
      )}
    </div>
  );
}
