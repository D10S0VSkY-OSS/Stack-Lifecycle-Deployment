"use client";

import { Button } from "@sld/ui";
import { ColorSwatchGroup } from "@sld/ui/color-swatch-group";
import { useTranslations } from "@/lib/i18n-client";
import { cssColor, isChartColor, THEME_COLORS } from "../lib/chart-color";

type Props = { value: unknown; onChange: (color: string | undefined) => void };

/** The chart's own colour: a theme token (follows light, dark and the theme) or a hex. */
export function ColorField({ value, onChange }: Props) {
  const t = useTranslations("analytics.spec");
  const current = isChartColor(value) ? value : undefined;
  const name = (token: string) =>
    token.startsWith("chart-")
      ? t("colorSeries", { n: token.slice("chart-".length) })
      : t(`colorNames.${token}`);
  const options = THEME_COLORS.map((token) => ({
    value: token,
    label: name(token),
    swatch: cssColor(token),
  }));
  return (
    <div className="flex flex-col gap-1 sm:col-span-2">
      <span className="text-sm font-medium">{t("color")}</span>
      <div className="flex flex-wrap items-center gap-3">
        <ColorSwatchGroup
          label={t("color")}
          options={options}
          value={current}
          onValueChange={(next) => onChange(isChartColor(next) ? next : undefined)}
          customLabel={t("colorCustom")}
        />
        {current && (
          <Button type="button" size="sm" variant="ghost" onClick={() => onChange(undefined)}>
            {t("colorReset")}
          </Button>
        )}
      </div>
    </div>
  );
}
