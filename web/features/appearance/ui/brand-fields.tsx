"use client";

import { Input, Select } from "@sld/ui";
import { ColorSwatchGroup } from "@sld/ui/color-swatch-group";
import {
  ACCENT_COLORS,
  BACKGROUND_COLORS,
  PRIMARY_COLORS,
  TEXT_COLORS,
} from "@sld/ui/workspace-branding";
import { useTranslations } from "@/lib/i18n-client";
import { BRAND_FONTS, PLATFORM_NAME_MAX, type Branding } from "../lib/branding";
import styles from "./appearance.module.css";

export type FieldProps = { draft: Branding; set: (patch: Partial<Branding>) => void };

type ColourKey = "primary" | "accent" | "background" | "text";
const PALETTES: Record<ColourKey, readonly string[]> = {
  primary: PRIMARY_COLORS,
  accent: ACCENT_COLORS,
  background: BACKGROUND_COLORS,
  text: TEXT_COLORS,
};

function ColourField(props: FieldProps & { name: ColourKey }) {
  const t = useTranslations("appearance.brand");
  const { name, draft, set } = props;
  return (
    <div className={styles.field}>
      <span className={styles.label}>{t(name)}</span>
      <ColorSwatchGroup
        customLabel={`${t(name)}: ${t("custom")}`}
        label={t(name)}
        onValueChange={(value) => set({ [name]: value })}
        options={PALETTES[name].map((value) => ({ value }))}
        value={draft[name]}
      />
    </div>
  );
}

/** Two colour pickers side by side under one legend (brand, or background and text). */
export function ColourPair(props: FieldProps & { legend: string; names: [ColourKey, ColourKey]; help?: string }) {
  const { legend, names, help, ...field } = props;
  return (
    <fieldset className={styles.fieldset}>
      <legend className={styles.sectionTitle}>{legend}</legend>
      <div className={styles.columns}>
        <ColourField {...field} name={names[0]} />
        <ColourField {...field} name={names[1]} />
      </div>
      {help ? <p className={styles.help}>{help}</p> : null}
    </fieldset>
  );
}

export function NameField({ draft, set }: FieldProps) {
  const t = useTranslations("appearance.brand");
  return (
    <div className={styles.field}>
      <label className={styles.label} htmlFor="platform-name">
        {t("name")}
      </label>
      <Input
        aria-describedby="platform-name-help"
        id="platform-name"
        maxLength={PLATFORM_NAME_MAX}
        onChange={(event) => set({ name: event.target.value.trim() ? event.target.value : undefined })}
        placeholder={t("namePlaceholder")}
        value={draft.name ?? ""}
      />
      <p className={styles.help} id="platform-name-help">
        {t("nameHelp")}
      </p>
    </div>
  );
}

export function FontField({ draft, set }: FieldProps) {
  const t = useTranslations("appearance.brand");
  return (
    <div className={styles.field}>
      <label className={styles.label} htmlFor="brand-font">
        {t("font")}
      </label>
      <Select
        aria-describedby="brand-font-help"
        id="brand-font"
        onChange={(event) => set({ font: (event.target.value || undefined) as Branding["font"] })}
        value={draft.font ?? ""}
      >
        <option value="">{t("fonts.theme")}</option>
        {Object.keys(BRAND_FONTS).map((font) => (
          <option key={font} value={font}>
            {t(`fonts.${font}`)}
          </option>
        ))}
      </Select>
      <p className={styles.help} id="brand-font-help">
        {t("fontHelp")}
      </p>
    </div>
  );
}
