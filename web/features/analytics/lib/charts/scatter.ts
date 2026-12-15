/**
 * Scatter / bubble. A text category names each point (x, y and an optional size from
 * the value columns); a numeric category is the x axis itself. The group column
 * colours the points, one series per group.
 */
import type { ChartColours, ChartInput, EChartsOption } from "../chart-input";
import {
  column,
  coloursFor,
  escapeHtml,
  formatNumber,
  keptNames,
  labelOf,
  legendFor,
  num,
  otherLabel,
  tooltipStyle,
  valueAxis,
  type Builder,
} from "./shared";

interface Axes {
  labelled: boolean;
  x?: string;
  y?: string;
  size?: string;
}

interface Point {
  name: string;
  value: [number, number, number | null];
  symbolSize: number;
}

function axesOf(input: ChartInput): Axes {
  const category = column(input, input.category_column);
  const labelled = category.some((v) => v !== null && v !== "" && num(v) === null);
  const numeric = input.columns.filter(
    (c) =>
      c !== input.category_column &&
      c !== input.group_column &&
      column(input, c).some((v) => num(v) !== null),
  );
  const values = input.value_columns.filter((c) => numeric.includes(c));
  const pick = (index: number, taken: (string | undefined)[]) =>
    values[index] ?? numeric.find((c) => !taken.includes(c));
  if (!labelled) return { labelled, x: input.category_column, y: pick(0, []) };
  const x = pick(0, []);
  const y = pick(1, [x]);
  return { labelled, x, y, size: pick(2, [x, y]) };
}

function pointsOf(input: ChartInput, axes: Axes): { group: string; point: Point }[] {
  const [names, xs, ys, sizes, groups] = [
    column(input, input.category_column),
    column(input, axes.x),
    column(input, axes.y),
    column(input, axes.size),
    column(input, input.group_column),
  ];
  const maxSize = Math.max(1, ...sizes.map((v) => Math.abs(num(v) ?? 0)));
  const bubble = (size: number | null) =>
    axes.size ? 10 + 36 * Math.sqrt(Math.abs(size ?? 0) / maxSize) : 12;
  return names.flatMap((name, i) => {
    const [x, y, size] = [num(xs[i]), num(ys[i]), num(sizes[i])];
    if (x === null || y === null) return [];
    const point: Point = {
      name: axes.labelled ? labelOf(name) : "",
      value: [x, y, size],
      symbolSize: bubble(size),
    };
    return [{ group: input.group_column ? labelOf(groups[i]) : (axes.y ?? ""), point }];
  });
}

/** Points per group, the smallest groups (by point count) folded into "Other". */
function groupPoints(input: ChartInput, axes: Axes): Map<string, Point[]> {
  const points = pointsOf(input, axes);
  const counts = new Map<string, number>();
  points.forEach(({ group }) => counts.set(group, (counts.get(group) ?? 0) + 1));
  const kept = keptNames(counts);
  const groups = new Map<string, Point[]>();
  points.forEach(({ group, point }) => {
    const key = kept.has(group) ? group : otherLabel(input);
    groups.set(key, [...(groups.get(key) ?? []), point]);
  });
  return groups;
}

function tooltip(axes: Axes, colours: ChartColours, locale?: string): EChartsOption {
  const line = (name: string | undefined, value: number | null | undefined) =>
    name ? `${escapeHtml(name)}: ${formatNumber(value, locale)}` : "";
  return {
    trigger: "item",
    formatter: (p: { name?: string; seriesName?: string; value?: (number | null)[] }) => {
      const v = p.value ?? [];
      return [
        p.name ? `<b>${escapeHtml(p.name)}</b>` : "",
        escapeHtml(p.seriesName ?? ""),
        line(axes.x, v[0]),
        line(axes.y, v[1]),
        line(axes.size, v[2]),
      ]
        .filter(Boolean)
        .join("<br/>");
    },
    ...tooltipStyle(colours),
  };
}

export const scatterChart: Builder = (input, colours) => {
  const axes = axesOf(input);
  const groups = groupPoints(input, axes);
  const colourOf = coloursFor([...groups.keys()], input, colours);
  const legend = legendFor(groups.size, colours);
  const axisName = { nameTextStyle: { color: colours.muted }, scale: true };
  return {
    tooltip: tooltip(axes, colours, input.locale),
    legend,
    grid: {
      left: 16,
      right: axes.labelled ? 72 : 32,
      top: legend ? 40 : 28,
      bottom: 16,
      outerBoundsMode: "same",
    },
    xAxis: valueAxis(colours, input.locale, {
      ...axisName,
      name: axes.x,
      nameLocation: "middle",
      nameGap: 28,
    }),
    yAxis: valueAxis(colours, input.locale, { ...axisName, name: axes.y }),
    series: [...groups.entries()].map(([name, data]) => ({
      type: "scatter",
      name,
      itemStyle: { color: colourOf[name], opacity: 0.75, borderColor: colours.surface },
      label: axes.labelled
        ? { show: true, position: "top", formatter: "{b}", color: colours.muted, fontSize: 11 }
        : undefined,
      labelLayout: { hideOverlap: true },
      emphasis: { focus: "series" },
      data,
    })),
  };
};
