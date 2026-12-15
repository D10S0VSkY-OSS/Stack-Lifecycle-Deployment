"use client";

import { useThemeMode } from "@sld/ui";
import { THEME_PRESETS, type ThemePreset } from "@sld/ui/theme-presets";
import { useTranslations } from "@/lib/i18n-client";
import page from "./appearance.module.css";
import styles from "./theme-preset-picker.module.css";

/** A miniature of the preset, painted by its own tokens (data-flavor on the element). */
function PresetPreview({ preset }: { preset: ThemePreset }) {
  const t = useTranslations("appearance.theme");
  return (
    <span aria-hidden className={styles.preview} data-flavor={preset} data-theme={useThemeMode()}>
      <span className={styles.previewSidebar} />
      <span className={styles.previewBody}>
        <span className={styles.previewSample}>{t("sample")}</span>
        <span className={styles.previewLine} />
        <span className={styles.previewPills}>
          <span className={styles.previewPrimary} />
          <span className={styles.previewMuted} />
        </span>
      </span>
    </span>
  );
}

/** The preset cards: one radio group; the drawer paints the pick at once, saves on "Guardar". */
export function ThemePresetPicker(props: { value: ThemePreset; onChange: (preset: ThemePreset) => void }) {
  const t = useTranslations("appearance.theme");
  return (
    <section aria-labelledby="appearance-theme" className={page.section}>
      <h3 className={page.sectionTitle} id="appearance-theme">
        {t("title")}
      </h3>
      <p className={page.help}>{t("help")}</p>
      <div aria-label={t("label")} className={styles.presets} role="radiogroup">
        {THEME_PRESETS.map((preset) => (
          <label className={styles.preset} key={preset}>
            <input
              checked={props.value === preset}
              className={styles.presetInput}
              name="theme-preset"
              onChange={() => props.onChange(preset)}
              type="radio"
              value={preset}
            />
            <PresetPreview preset={preset} />
            <span className={styles.presetName}>{t(`presets.${preset}.name`)}</span>
            <span className={styles.presetDescription}>{t(`presets.${preset}.description`)}</span>
          </label>
        ))}
      </div>
    </section>
  );
}
