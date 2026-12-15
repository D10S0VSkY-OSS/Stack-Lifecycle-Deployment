/** The UI's languages. Spanish is the default and the source every other one mirrors. */
export const LOCALES = ["es", "en", "fr", "de", "pt"] as const;
export type Locale = (typeof LOCALES)[number];
export const DEFAULT_LOCALE: Locale = "es";

/** The language picked on the sign-in page (no account yet); readable by the page's JS. */
export const LOCALE_COOKIE = "sld_locale";

export const isLocale = (value: unknown): value is Locale => LOCALES.includes(value as Locale);

/** Each language by its own name: never translated, so it sits here, not in messages. */
export const LOCALE_NAMES: Record<Locale, string> = {
  es: "Español",
  en: "English",
  fr: "Français",
  de: "Deutsch",
  pt: "Português",
};

/** The regional tag Intl formats numbers and dates with. Portuguese is pt-PT. */
export const INTL_TAG: Record<Locale, string> = {
  es: "es-ES",
  en: "en-GB",
  fr: "fr-FR",
  de: "de-DE",
  pt: "pt-PT",
};

function weighted(part: string): [number, string] {
  const [tag = "", ...params] = part.trim().split(";");
  const quality = params.find((p) => p.trim().startsWith("q="))?.trim().slice(2);
  const weight = quality === undefined ? 1 : Number(quality);
  return [Number.isFinite(weight) ? weight : 0, tag.trim().split("-")[0]!.toLowerCase()];
}

/** The best supported language of an Accept-Language header (same rule as the API's). */
export function browserLocale(header: string | null | undefined): Locale | undefined {
  const ranked = (header ?? "").slice(0, 256).split(",").map(weighted);
  // sort is stable: equal weights keep the header's order.
  ranked.sort((a, b) => b[0] - a[0]);
  return ranked.find(([weight, tag]) => weight > 0 && isLocale(tag))?.[1] as Locale | undefined;
}

/** The sign-in page's pick, else the browser's languages, else Spanish. */
export function initialLocale(cookie: string | undefined, header: string | null): Locale {
  return isLocale(cookie) ? cookie : (browserLocale(header) ?? DEFAULT_LOCALE);
}
