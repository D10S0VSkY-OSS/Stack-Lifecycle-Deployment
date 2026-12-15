"use client";

import { Input, Label, Select } from "@sld/ui";
import { useLocale, useTranslations } from "@/lib/i18n-client";
import type { Locale } from "@/lib/locales";
import {
  CUSTOM_TERM,
  projectTerm,
  TERM_PRESETS,
  type ProjectTermSetting,
} from "../lib/project-term";
import styles from "./term-picker.module.css";

type Props = {
  value: ProjectTermSetting;
  onChange: (value: ProjectTermSetting) => void;
  name: string;
};

function preset(key: string, locale: Locale): ProjectTermSetting {
  const blank = { key, singular: "", plural: "", gender: "m" } as const;
  const { singular, plural, gender } = projectTerm(blank, locale);
  return { key, singular, plural, gender };
}
const capital = (word: string) => word.charAt(0).toLocaleUpperCase() + word.slice(1);

function PresetCard(props: Props & { term: string }) {
  const t = useTranslations("projectTerm.presets");
  const words = preset(props.term, useLocale());
  return (
    <label className={styles.card}>
      <input
        checked={props.value.key === props.term}
        className={styles.input}
        name={props.name}
        onChange={() => props.onChange(words)}
        type="radio"
        value={props.term}
      />
      <span className={styles.name}>{capital(words.singular)}</span>
      <span className={styles.example}>{t(`${props.term}.example`)}</span>
    </label>
  );
}

function CustomFields({ value, onChange, name }: Props) {
  const t = useTranslations("projectTerm.settings");
  const set = (patch: Partial<ProjectTermSetting>) => onChange({ ...value, ...patch });
  return (
    <div className={styles.custom}>
      {(["singular", "plural"] as const).map((field) => (
        <div className={styles.field} key={field}>
          <Label htmlFor={`${name}-${field}`}>{t(field)}</Label>
          <Input
            aria-describedby={`${name}-hint`}
            id={`${name}-${field}`}
            maxLength={24}
            onChange={(e) => set({ [field]: e.target.value })}
            required
            value={value[field]}
          />
        </div>
      ))}
      <div className={styles.field}>
        <Label htmlFor={`${name}-gender`}>{t("gender")}</Label>
        <Select
          id={`${name}-gender`}
          onChange={(e) => set({ gender: e.target.value === "f" ? "f" : "m" })}
          value={value.gender}
        >
          <option value="m">{t("masculine")}</option>
          <option value="f">{t("feminine")}</option>
        </Select>
      </div>
      <p className={styles.example} id={`${name}-hint`}>
        {t("labelHint")}
      </p>
    </div>
  );
}

/** How the chosen words read in three real UI phrases. */
function Preview({ value }: { value: ProjectTermSetting }) {
  const t = useTranslations("projectTerm.settings");
  const values = projectTerm(value, useLocale()).values;
  const phrase = (key: string) => t(key, values);
  return (
    <div aria-live="polite" className={styles.preview}>
      <strong>{t("preview")}:</strong>
      <span>{phrase("previewNew")}</span>
      <span>{phrase("previewAll")}</span>
      <span>{phrase("previewThe")}</span>
    </div>
  );
}

/** The presets as radio cards, plus "Personalizado" with its own words and a preview. */
export function TermPicker(props: Props) {
  const t = useTranslations("projectTerm.settings");
  const custom = props.value.key === CUSTOM_TERM;
  return (
    <fieldset className={styles.group}>
      <legend className="sr-only">{t("legend")}</legend>
      <div className={styles.presets} role="radiogroup" aria-label={t("legend")}>
        {TERM_PRESETS.map((term) => (
          <PresetCard key={term} term={term} {...props} />
        ))}
        <label className={styles.card}>
          <input
            checked={custom}
            className={styles.input}
            name={props.name}
            onChange={() => props.onChange({ ...props.value, key: CUSTOM_TERM })}
            type="radio"
            value={CUSTOM_TERM}
          />
          <span className={styles.name}>{t("custom")}</span>
          <span className={styles.example}>{t("customExample")}</span>
        </label>
      </div>
      {custom && <CustomFields {...props} />}
      <Preview value={props.value} />
    </fieldset>
  );
}
