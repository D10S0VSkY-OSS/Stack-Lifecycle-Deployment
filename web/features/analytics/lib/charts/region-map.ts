/** The world map's ECharts option: one bubble per region and provider, sized by count. */
import type { RegionRow } from "../../contracts";
import type { ChartColours, EChartsOption } from "../chart-input";
import { regionPoint } from "../region-coordinates";
import { tooltipStyle } from "./shared";

export const WORLD = "sld-world";
/** Fixed palette slot per provider, so a provider keeps its colour on every board. */
// New providers go after "other", so the colours already on boards stay.
const PROVIDER_SLOTS = ["aws", "gcp", "azure", "vps", "kubernetes", "other", "vsphere"];
const MIN_SIZE = 10;
const MAX_SIZE = 40;
/** Bubbles that carry their region's name on the map; the rest show it on hover. */
const LABELLED = 3;

export type RankedRegion = RegionRow & { share: number };

/** The busiest region-provider pairs first, each with its share of all deployments. */
export function topRegions(rows: RegionRow[], limit: number): RankedRegion[] {
  const total = rows.reduce((sum, row) => sum + row.deployments, 0) || 1;
  return [...rows]
    .sort((a, b) => b.deployments - a.deployments || a.region.localeCompare(b.region))
    .slice(0, limit)
    .map((row) => ({ ...row, share: row.deployments / total }));
}

export const providerColour = (provider: string, palette: string[]) => {
  const slot = PROVIDER_SLOTS.indexOf(provider);
  return palette[(slot < 0 ? PROVIDER_SLOTS.indexOf("other") : slot) % palette.length] ?? "";
};

/** Regions with a place on the map, and the ones without (listed under it). */
export function splitRegions(rows: RegionRow[]) {
  const placed = rows.filter((row) => regionPoint(row.region));
  const unplaced = rows.filter((row) => !regionPoint(row.region));
  return { placed, unplaced };
}

export function regionMapOption(rows: RegionRow[], colours: ChartColours): EChartsOption {
  const { placed } = splitRegions(rows);
  const most = Math.max(1, ...placed.map((row) => row.deployments));
  const size = (count: number) => MIN_SIZE + (MAX_SIZE - MIN_SIZE) * Math.sqrt(count / most);
  const providers = [...new Set(placed.map((row) => row.provider))];
  const key = (row: RegionRow) => `${row.region}/${row.provider}`;
  const labelled = new Set(topRegions(placed, LABELLED).map(key));
  return {
    tooltip: {
      trigger: "item",
      ...tooltipStyle(colours),
      formatter: (item: { seriesName: string; name: string; value: number[] }) =>
        `${item.seriesName} · ${item.name}: ${item.value[2]}`,
    },
    legend: { bottom: 0, textStyle: { color: colours.text } },
    geo: {
      map: WORLD,
      roam: false,
      silent: true,
      top: 8,
      bottom: 28,
      itemStyle: { areaColor: colours.grid, borderColor: colours.surface },
      emphasis: { disabled: true },
    },
    series: providers.map((provider) => ({
      type: "scatter",
      coordinateSystem: "geo",
      name: provider,
      itemStyle: {
        color: providerColour(provider, colours.palette),
        opacity: 0.85,
        borderColor: colours.surface,
      },
      data: placed
        .filter((row) => row.provider === provider)
        .map((row) => ({
          name: row.region,
          value: [...regionPoint(row.region)!, row.deployments],
          symbolSize: size(row.deployments),
          label: {
            show: labelled.has(key(row)),
            formatter: row.region,
            position: "right",
            color: colours.text,
            textBorderColor: colours.surface,
            textBorderWidth: 2,
            fontSize: 11,
          },
        })),
    })),
  };
}
