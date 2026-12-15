/** Funnel: stages from largest to smallest, each with its share of the first stage. */
import {
  coloursFor,
  foldSlices,
  formatNumber,
  haloLabel,
  otherLabel,
  slicesOf,
  tipLine,
  tooltipStyle,
  type Builder,
} from "./shared";

interface FunnelParam {
  marker?: string;
  name?: string;
  value?: number;
}

export const funnelChart: Builder = (input, colours) => {
  const stages = foldSlices(slicesOf(input), otherLabel(input));
  const colourOf = coloursFor(
    stages.map((s) => s.name),
    input,
    colours,
  );
  // A funnel narrows by definition, whatever order the rows came in.
  stages.sort((a, b) => b.value - a.value);
  const first = stages[0]?.value ?? 0;
  const format = (value: unknown) => formatNumber(value, input.locale);
  const share = (value: number | undefined) =>
    first > 0 ? `${format(((value ?? 0) / first) * 100)}%` : "—";
  return {
    tooltip: {
      trigger: "item",
      formatter: (p: FunnelParam) =>
        `${tipLine(p.marker, p.name ?? "", format(p.value))} (${share(p.value)})`,
      ...tooltipStyle(colours),
    },
    series: [
      {
        type: "funnel",
        sort: "none",
        left: "8%",
        right: "8%",
        top: 12,
        bottom: 12,
        minSize: "18%",
        maxSize: "100%",
        gap: 2,
        itemStyle: { borderColor: colours.surface, borderWidth: 1 },
        label: {
          position: "inside",
          ...haloLabel(colours),
          formatter: (p: FunnelParam) => `${p.name}\n${format(p.value)} · ${share(p.value)}`,
        },
        labelLine: { show: false },
        data: stages.map((s) => ({ ...s, itemStyle: { color: colourOf[s.name] } })),
      },
    ],
  };
};
