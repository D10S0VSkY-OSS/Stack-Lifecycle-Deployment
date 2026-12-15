"use client";

import { Chart, cssVar, registerMap, useThemeVersion, type ChartClick } from "@sld/ui/chart";
import { paletteColors } from "@sld/ui/chart-palettes";
import { Skeleton } from "@sld/ui/skeleton";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { useTranslations } from "@/lib/i18n-client";
import type { RegionRow } from "../contracts";
import { regionMapOption, splitRegions, WORLD } from "../lib/charts/region-map";
import styles from "./dashboard.module.css";
import { useDashboardsApi } from "./use-dashboards-api";

const FOOTER = 64; // the strip under the map: a region's deployments or the unplaced ones

/** Natural Earth land, bundled (no fetch to another site); registered once. */
const useWorld = () =>
  useQuery({
    queryKey: ["geo", WORLD],
    staleTime: Infinity,
    queryFn: async () => {
      const world = await import("../lib/world-land.json");
      registerMap(WORLD, world.default as never);
      return true;
    },
  });

function colours() {
  const dark = getComputedStyle(document.documentElement).colorScheme === "dark";
  return {
    palette: paletteColors("brand", cssVar, dark),
    text: cssVar("--fg").trim(),
    muted: cssVar("--text-muted").trim(),
    grid: cssVar("--border").trim(),
    surface: cssVar("--card").trim(),
  };
}

function Picked({ rows, onClose }: { rows: RegionRow[]; onClose: () => void }) {
  const t = useTranslations("analytics.map");
  const items = rows.flatMap((row) => row.items);
  return (
    <div className={styles.mapFooter}>
      <p className={styles.mapFooterTitle}>
        {t("picked", { region: rows[0]?.region ?? "" })}
        <button type="button" className={styles.mapClose} onClick={onClose}>
          {t("close")}
        </button>
      </p>
      <ul className={styles.mapList}>
        {items.map((item) => (
          <li key={item.id}>
            <Link href={`/deploys/${item.id}`}>{item.name}</Link>
            {item.environment ? ` · ${item.environment}` : ""}
          </li>
        ))}
      </ul>
    </div>
  );
}

function Unplaced({ rows }: { rows: RegionRow[] }) {
  const t = useTranslations("analytics.map");
  if (!rows.length) return null;
  return (
    <div className={styles.mapFooter}>
      <p className={styles.mapFooterTitle}>{t("unplaced")}</p>
      <ul className={styles.mapList}>
        {rows.map((row) => (
          <li key={`${row.region}-${row.provider}`}>
            {`${row.region} · ${row.provider} · ${t("count", { count: row.deployments })}`}
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Deployments by region on a world map: bubble size = count, colour = provider; a
 * click lists what runs there. Loaded lazily, like every chart. */
export default function RegionMap({ height }: { height: number }) {
  const t = useTranslations("analytics.map");
  useThemeVersion(); // re-render, and so re-read the CSS colours, when the theme changes
  const { deploymentRegions } = useDashboardsApi();
  const world = useWorld();
  const regions = useQuery({ queryKey: ["dashboard", "regions"], queryFn: deploymentRegions });
  const [picked, setPicked] = useState<string | null>(null);
  if (world.isPending || regions.isPending) return <Skeleton height={height} />;
  if (regions.isError || world.isError) return <p className={styles.help}>{t("failed")}</p>;
  const rows = regions.data;
  if (!rows.length) return <p className={styles.help}>{t("none")}</p>;
  const here = rows.filter((row) => row.region === picked);
  const pick = (click: ChartClick) => setPicked(click.name ?? null);
  return (
    <div>
      <Chart
        option={regionMapOption(rows, colours())}
        label={t("label")}
        height={height - FOOTER}
        onClick={pick}
      />
      {here.length ? (
        <Picked rows={here} onClose={() => setPicked(null)} />
      ) : (
        <Unplaced rows={splitRegions(rows).unplaced} />
      )}
    </div>
  );
}
