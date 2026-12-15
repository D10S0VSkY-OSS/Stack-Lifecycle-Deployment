/** Sankey from long rows: source (category) → target (group) with the first value. */
import type { ChartColours, EChartsOption } from "../chart-input";
import {
  column,
  coloursFor,
  escapeHtml,
  formatNumber,
  haloLabel,
  labelOf,
  MAX_SERIES,
  num,
  tooltipStyle,
  type Builder,
} from "./shared";

interface Link {
  source: string;
  target: string;
  value: number;
}

/** Sums repeated pairs; drops self-loops and non-positive flows (ECharts cannot draw them). */
function linksOf(sources: string[], targets: string[], values: (number | null)[]): Link[] {
  const sums = new Map<string, Link>();
  sources.forEach((source, i) => {
    const target = targets[i] ?? "";
    const value = values[i] ?? 0;
    if (source === target || value <= 0) return;
    const key = JSON.stringify([source, target]);
    const link = sums.get(key) ?? { source, target, value: 0 };
    link.value += value;
    sums.set(key, link);
  });
  return [...sums.values()];
}

interface SankeyParam {
  dataType?: "node" | "edge";
  name?: string;
  value?: number;
  data?: { source?: string; target?: string };
}

function tooltip(colours: ChartColours, locale?: string): EChartsOption {
  return {
    trigger: "item",
    formatter: (p: SankeyParam) => {
      const edge = p.dataType === "edge" && p.data;
      const title = edge ? `${p.data?.source ?? ""} → ${p.data?.target ?? ""}` : (p.name ?? "");
      return `<b>${escapeHtml(title)}</b><br/>${formatNumber(p.value, locale)}`;
    },
    ...tooltipStyle(colours),
  };
}

export const sankeyChart: Builder = (input, colours) => {
  if (!input.group_column) return null;
  const links = linksOf(
    column(input, input.category_column).map(labelOf),
    column(input, input.group_column).map(labelOf),
    column(input, input.value_columns[0]).map(num),
  );
  const names = [...new Set(links.flatMap((l) => [l.source, l.target]))];
  const fixed = input.options?.colors ?? {};
  const paletteColour = coloursFor(names, input, colours);
  // Past the categorical slots one hue for all, so colours never cycle.
  const many = names.length > MAX_SERIES;
  const colourOf = (name: string) =>
    many ? (fixed[name] ?? colours.palette[0]) : paletteColour[name];
  return {
    tooltip: tooltip(colours, input.locale),
    series: [
      {
        type: "sankey",
        top: 12,
        bottom: 12,
        left: 8,
        right: 96,
        nodeGap: 10,
        emphasis: { focus: "adjacency" },
        label: { ...haloLabel(colours), color: colours.text },
        lineStyle: { color: "gradient", opacity: 0.35, curveness: 0.5 },
        data: names.map((name) => ({ name, itemStyle: { color: colourOf(name) } })),
        links,
      },
    ],
  };
};
