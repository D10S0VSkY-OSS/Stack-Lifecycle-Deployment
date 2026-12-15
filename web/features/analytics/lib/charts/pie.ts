/** Pie / donut: one slice per category, the smallest folded into "Other". */
import type { EChartsOption } from "../chart-input";
import { sortTable } from "./series-table";
import {
  coloursFor,
  foldSlices,
  formatNumber,
  legendFor,
  otherLabel,
  slicesOf,
  tipLine,
  tooltipStyle,
  type Builder,
  type Slice,
} from "./shared";

interface PieParam {
  marker?: string;
  name?: string;
  value?: number;
  percent?: number;
}

function sortedSlices(
  slices: Slice[],
  mode: Parameters<typeof sortTable>[1],
  locale: string | undefined,
): Slice[] {
  const table = sortTable(
    {
      categories: slices.map((s) => s.name),
      series: [{ name: "", values: slices.map((s) => s.value) }],
    },
    mode,
    locale,
  );
  const values = table.series[0]?.values ?? [];
  return table.categories.map((name, i) => ({ name, value: values[i] ?? 0 }));
}

/** Pie legend on the right, each name with its share: no labels to collide with. */
function sideLegend(
  legend: EChartsOption | undefined,
  slices: Slice[],
  locale: string | undefined,
): EChartsOption | undefined {
  const total = slices.reduce((sum, s) => sum + s.value, 0) || 1;
  const percent = (s: Slice) => `${formatNumber((s.value / total) * 100, locale)}%`;
  const share = new Map(slices.map((s) => [s.name, percent(s)]));
  const textStyle = { ...(legend?.textStyle as object), width: 200, overflow: "truncate" };
  // Share first, so truncating a long name never hides it.
  const formatter = (name: string) => `${share.get(name) ?? ""}  ${name}`;
  return (
    legend && { ...legend, top: "middle", left: "60%", orient: "vertical", formatter, textStyle }
  );
}

export const pieChart: Builder = (input, colours) => {
  const options = input.options ?? {};
  const donut = options.donut !== false;
  const folded = foldSlices(slicesOf(input), otherLabel(input));
  const colourOf = coloursFor(
    folded.map((s) => s.name),
    input,
    colours,
  );
  const slices = sortedSlices(folded, options.sort, input.locale);
  const share = (p: PieParam) => `${formatNumber(p.percent, input.locale)}%`;
  return {
    tooltip: {
      trigger: "item",
      formatter: (p: PieParam) =>
        `${tipLine(p.marker, p.name ?? "", formatNumber(p.value, input.locale))} (${share(p)})`,
      ...tooltipStyle(colours),
    },
    legend: sideLegend(legendFor(slices.length, colours), slices, input.locale),
    series: [
      {
        type: "pie",
        radius: donut ? ["45%", "72%"] : ["0%", "72%"],
        center: ["30%", "52%"],
        itemStyle: { borderColor: colours.surface, borderWidth: 2 },
        label: {
          show: options.show_values === true,
          color: colours.muted,
          formatter: (p: PieParam) =>
            options.show_values ? `${formatNumber(p.value, input.locale)} · ${share(p)}` : share(p),
        },
        labelLayout: { hideOverlap: true },
        minShowLabelAngle: 4,
        data: slices.map((s) => ({
          ...s,
          itemStyle: { color: colourOf[s.name] },
        })),
      },
    ],
  };
};
