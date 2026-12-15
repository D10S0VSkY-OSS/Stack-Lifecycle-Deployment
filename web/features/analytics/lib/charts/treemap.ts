/** Treemap: areas by value, optionally nested under a parent (group column). */
import type { ChartColours, ChartInput, EChartsOption } from "../chart-input";
import {
  column,
  coloursFor,
  escapeHtml,
  foldSlices,
  formatNumber,
  haloLabel,
  keptNames,
  labelOf,
  num,
  otherLabel,
  tooltipStyle,
  type Builder,
  type Slice,
} from "./shared";

interface Node extends Slice {
  children?: Slice[];
}

interface Leaf extends Slice {
  parent: string;
}

function leavesOf(input: ChartInput): Leaf[] {
  const parents = column(input, input.group_column);
  const values = column(input, input.value_columns[0]);
  return column(input, input.category_column)
    .map((category, i) => ({
      name: labelOf(category),
      parent: labelOf(parents[i]),
      value: num(values[i]) ?? 0,
    }))
    .filter((leaf) => leaf.value > 0); // a treemap cannot draw zero or negative areas
}

/** Parents ranked by total; the smallest merge into one "Other" parent. */
function nestedNodes(leaves: Leaf[], other: string): Node[] {
  const totals = new Map<string, number>();
  leaves.forEach((l) => totals.set(l.parent, (totals.get(l.parent) ?? 0) + l.value));
  const kept = keptNames(totals);
  const nodes = new Map<string, Node>();
  leaves.forEach(({ name, parent, value }) => {
    const key = kept.has(parent) ? parent : other;
    const node = nodes.get(key) ?? { name: key, value: 0, children: [] };
    node.value += value;
    node.children?.push({ name, value });
    nodes.set(key, node);
  });
  return [...nodes.values()];
}

const NESTED_LEVELS = [
  { itemStyle: { borderWidth: 0, gapWidth: 3 }, upperLabel: { show: false } },
  { itemStyle: { borderWidth: 2, gapWidth: 1 }, upperLabel: { show: true, height: 20 } },
  { colorSaturation: [0.35, 0.6], itemStyle: { borderWidth: 1, gapWidth: 1 } },
];

interface TreemapParam {
  name?: string;
  value?: number;
  treePathInfo?: { name: string }[];
}

function tooltip(total: number, colours: ChartColours, locale?: string): EChartsOption {
  return {
    trigger: "item",
    formatter: (p: TreemapParam) => {
      const path = (p.treePathInfo ?? []).map((t) => t.name).filter(Boolean);
      const share = total > 0 ? ((p.value ?? 0) / total) * 100 : 0;
      const title = escapeHtml(path.join(" › ") || (p.name ?? ""));
      const value = formatNumber(p.value, locale);
      return `<b>${title}</b><br/>${value} (${formatNumber(share, locale)}%)`;
    },
    ...tooltipStyle(colours),
  };
}

export const treemapChart: Builder = (input, colours) => {
  const leaves = leavesOf(input);
  const nested = Boolean(input.group_column);
  const nodes: Node[] = nested
    ? nestedNodes(leaves, otherLabel(input))
    : foldSlices(leaves, otherLabel(input));
  // Colours by first appearance, before ranking, so they follow the entity.
  const colourOf = coloursFor(
    nodes.map((n) => n.name),
    input,
    colours,
  );
  nodes.sort((a, b) => b.value - a.value);
  const total = nodes.reduce((sum, n) => sum + n.value, 0);
  return {
    tooltip: tooltip(total, colours, input.locale),
    series: [
      {
        type: "treemap",
        top: 4,
        left: 4,
        right: 4,
        bottom: 4,
        roam: false,
        nodeClick: false,
        breadcrumb: { show: false },
        label: { show: true, overflow: "truncate", ...haloLabel(colours) },
        upperLabel: haloLabel(colours),
        itemStyle: { borderColor: colours.surface, borderWidth: 2, gapWidth: 2 },
        levels: nested ? NESTED_LEVELS : undefined,
        data: nodes.map((n) => ({ ...n, itemStyle: { color: colourOf[n.name] } })),
      },
    ],
  };
};
