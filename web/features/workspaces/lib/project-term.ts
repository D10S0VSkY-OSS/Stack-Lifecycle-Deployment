import { presetWords, termValues, type TermWords, type Values } from "@/lib/i18n";
import { DEFAULT_LOCALE, type Locale } from "@/lib/locales";

/** What a workspace calls its projects, as the API answers it (a label only). */
export type ProjectTermSetting = TermWords & { key: string };

export const TERM_PRESETS = [
  "project",
  "application",
  "squad",
  "team",
  "account",
  "service",
  "product",
] as const;

export const CUSTOM_TERM = "custom";

export type ProjectTerm = ProjectTermSetting & { values: Values };

/** The default term: what a new workspace says until its owner picks another word. */
export const DEFAULT_SETTING: ProjectTermSetting = {
  key: "project",
  singular: "proyecto",
  plural: "proyectos",
  gender: "m",
};

/** A preset's words come from the messages (they follow the UI's language); custom words
 * are the owner's own. Nothing known yet: the default preset. */
export function projectTerm(
  setting?: ProjectTermSetting | null,
  locale: Locale = DEFAULT_LOCALE,
): ProjectTerm {
  const key = setting?.key ?? "project";
  const preset = key === CUSTOM_TERM ? undefined : presetWords(key, locale);
  const words: TermWords = preset ?? setting ?? presetWords("project", locale)!;
  return { key, ...words, values: termValues(words) };
}

const LABEL = /^\p{L}+( \p{L}+)*$/u;

/** The API's rule: 1-24 letters, single spaces between words. */
export const isLabel = (value: string) => value.length <= 24 && LABEL.test(value);

/** The PATCH / create body: a preset is its key; custom carries its own words. */
export function termBody(setting: ProjectTermSetting) {
  if (setting.key !== CUSTOM_TERM) return { key: setting.key };
  const { key, gender } = setting;
  return { key, singular: setting.singular.trim(), plural: setting.plural.trim(), gender };
}

export const validTerm = (setting: ProjectTermSetting) => {
  const body = termBody(setting);
  return !("singular" in body) || (isLabel(body.singular) && isLabel(body.plural));
};
