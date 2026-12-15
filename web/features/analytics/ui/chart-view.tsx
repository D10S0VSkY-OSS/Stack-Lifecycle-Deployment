"use client";

import { Chart, cssVar, useThemeVersion } from "@sld/ui/chart";
import { paletteColors, type PaletteName } from "@sld/ui/chart-palettes";
import { useIntlTag } from "@/lib/i18n-client";
import type { ChartInput } from "../lib/chart-input";
import { isChartColor, resolvedColor, withColorFirst } from "../lib/chart-color";
import { toEChartsOption } from "../lib/echart-option";

type Props = { input: ChartInput; label: string; height: number };

function themeColours(palette: string[]) {
  return {
    palette,
    text: cssVar("--fg").trim(),
    muted: cssVar("--text-muted").trim(),
    grid: cssVar("--border").trim(),
    surface: cssVar("--card").trim(),
  };
}

/** `slot:3` is the third colour of the chart's palette; a hex stays as it is. */
function resolveSlots(colors: Record<string, string> | undefined, palette: string[]) {
  const slot = (value: string) => Number(value.match(/^slot:([1-8])$/)?.[1] ?? 0);
  return Object.fromEntries(
    Object.entries(colors ?? {}).map(([name, value]) => {
      const n = slot(value);
      return [name, n ? (palette[(n - 1) % palette.length] ?? value) : value];
    }),
  );
}

function currentPalette(name: PaletteName): string[] {
  const dark = getComputedStyle(document.documentElement).colorScheme === "dark";
  return paletteColors(name, cssVar, dark);
}

/** Loaded lazily: the chart library never reaches pages without charts. */
export default function ChartView({ input, label, height }: Props) {
  useThemeVersion(); // re-render, and so re-read the CSS colours, when the theme changes
  const own = isChartColor(input.options?.color) ? input.options.color : undefined;
  const palette = withColorFirst(
    own && resolvedColor(own, cssVar),
    currentPalette(input.options?.palette ?? "brand"),
  );
  const colors = resolveSlots(input.options?.colors, palette);
  const locale = useIntlTag();
  const option = toEChartsOption(
    { ...input, locale, options: { ...input.options, colors } },
    themeColours(palette),
  );
  return option ? <Chart option={option} label={label} height={height} /> : null;
}
