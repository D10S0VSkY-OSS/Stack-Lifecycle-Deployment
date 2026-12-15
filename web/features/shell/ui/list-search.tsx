"use client";

import { useState } from "react";
import { SearchField } from "@sld/ui/search-field";
import { useTranslations } from "@/lib/i18n-client";
import { matchesWords } from "../lib/search-results";

/** Client-side filter for a page's own list: every word typed must appear in `text(item)`. */
export function useListSearch<T>(items: readonly T[], text: (item: T) => string) {
  const [query, setQuery] = useState("");
  const shown = query.trim() ? items.filter((item) => matchesWords(text(item), query)) : [...items];
  return { query, setQuery, shown };
}

/** The search box above a list that the global search leaves out. */
export function ListSearch({ query, setQuery }: { query: string; setQuery: (query: string) => void }) {
  const t = useTranslations("common");
  return (
    <SearchField
      className="w-full max-w-sm [&_input]:w-full"
      label={t("searchList")}
      onChange={(event) => setQuery(event.target.value)}
      placeholder={t("searchListPlaceholder")}
      value={query}
    />
  );
}
