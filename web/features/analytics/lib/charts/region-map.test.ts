import { describe, expect, it } from "vitest";
import { providerColour, regionMapOption, splitRegions, topRegions } from "./region-map";

const row = (region: string, provider: string, deployments: number) => ({
  region,
  provider,
  deployments,
  items: [],
});
const colours = {
  palette: ["#a", "#b", "#c", "#d", "#e", "#f"],
  text: "#t",
  muted: "#m",
  grid: "#g",
  surface: "#s",
};

describe("region map", () => {
  it("keeps unknown regions off the map", () => {
    const rows = [row("us-east-1", "aws", 4), row("unknown", "other", 2), row("mars-1", "aws", 1)];
    const { placed, unplaced } = splitRegions(rows);
    expect(placed.map((r) => r.region)).toEqual(["us-east-1"]);
    expect(unplaced.map((r) => r.region)).toEqual(["unknown", "mars-1"]);
  });

  it("draws one series per provider, bubbles sized by count, coloured by provider", () => {
    const rows = [
      row("us-east-1", "aws", 4),
      row("eu-west-1", "aws", 1),
      row("us-central1", "gcp", 2),
    ];
    const option = regionMapOption(rows, colours);
    const series = option.series as {
      name: string;
      itemStyle: { color: string };
      data: { name: string; value: number[]; symbolSize: number }[];
    }[];
    expect(series.map((s) => [s.name, s.itemStyle.color])).toEqual([
      ["aws", "#a"],
      ["gcp", "#b"],
    ]);
    const [big, small] = series[0]!.data;
    expect(big!.value).toEqual([-77.5, 39.0, 4]);
    expect(big!.symbolSize).toBeGreaterThan(small!.symbolSize);
  });

  it("gives an unknown provider the last slot", () => {
    expect(providerColour("hetzner", colours.palette)).toBe("#f");
  });
});

describe("top regions", () => {
  it("ranks by count, ties by name, with each share of the total", () => {
    const rows = [row("b", "aws", 2), row("a", "gcp", 2), row("c", "aws", 4), row("d", "vps", 0)];
    const top = topRegions(rows, 3);
    expect(top.map((r) => r.region)).toEqual(["c", "a", "b"]);
    expect(top[0]!.share).toBe(0.5);
  });

  it("labels only the busiest bubbles and themes the tooltip", () => {
    const rows = ["us-east-1", "eu-west-1", "us-central1", "ap-south-1"].map((r, i) =>
      row(r, "aws", i + 1),
    );
    const option = regionMapOption(rows, colours);
    const [series] = option.series as { data: { name: string; label: { show: boolean } }[] }[];
    const shown = series!.data.filter((d) => d.label.show).map((d) => d.name);
    expect(shown).toEqual(["eu-west-1", "us-central1", "ap-south-1"]);
    expect((option.tooltip as { backgroundColor: string }).backgroundColor).toBe("#s");
  });
});
