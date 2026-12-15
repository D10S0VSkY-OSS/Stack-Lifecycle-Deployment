"use client";

import { ColorSwatchGroup } from "@sld/ui/color-swatch-group";
import { SIDEBAR_GRADIENTS } from "@sld/ui/workspace-branding";
import { useTranslations } from "@/lib/i18n-client";
import styles from "./appearance.module.css";

export type Gradient = { top?: string; bottom?: string };
type Props = { value: Gradient; onChange: (gradient: Gradient) => void };

const NONE = "none";
const FALLBACK = SIDEBAR_GRADIENTS[3];

/** Both stops: the one not picked yet shows, and saves, the navy preset's colour. */
export const withFallback = (g: Gradient) => ({
  top: g.top ?? FALLBACK.top,
  bottom: g.bottom ?? FALLBACK.bottom,
});

const key = (g: Gradient) => (g.top && g.bottom ? `${g.top},${g.bottom}` : NONE);

/** Sidebar gradient: a preset pair, or the top and bottom colours picked one by one. */
export function GradientField({ value, onChange }: Props) {
  const t = useTranslations("appearance.brand");
  const options = [
    { value: NONE, label: t("gradientNone"), swatch: "repeating-linear-gradient(135deg, var(--muted) 0 4px, var(--card) 4px 8px)" },
    ...SIDEBAR_GRADIENTS.map(({ top, bottom }) => ({
      value: `${top},${bottom}`,
      label: t("gradientOption", { top, bottom }),
      swatch: `linear-gradient(180deg, ${top}, ${bottom})`,
    })),
  ];
  const pickPreset = (picked: string) => {
    const [top, bottom] = picked === NONE ? [] : picked.split(",");
    onChange({ top, bottom });
  };
  return (
    <fieldset className={styles.fieldset}>
      <legend className={styles.sectionTitle}>{t("gradient")}</legend>
      <ColorSwatchGroup
        label={t("gradientPresets")}
        onValueChange={pickPreset}
        options={options}
        value={key(value)}
      />
      <div className={styles.gradientCustom}>
        {(["top", "bottom"] as const).map((stop) => (
          <label className={styles.inlineColor} key={stop}>
            <input
              onChange={(event) =>
                onChange({ ...withFallback(value), [stop]: event.target.value.toUpperCase() })
              }
              type="color"
              value={withFallback(value)[stop]}
            />
            {t(stop === "top" ? "gradientTop" : "gradientBottom")}
          </label>
        ))}
      </div>
      <p className={styles.help}>{t("gradientHelp")}</p>
    </fieldset>
  );
}
