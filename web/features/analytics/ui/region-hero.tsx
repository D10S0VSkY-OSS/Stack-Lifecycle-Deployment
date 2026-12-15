"use client";

import { Card } from "@sld/ui";
import { Skeleton } from "@sld/ui/skeleton";
import { useQuery } from "@tanstack/react-query";
import dynamic from "next/dynamic";
import { useTranslations } from "@/lib/i18n-client";
import type { RegionRow } from "../contracts";
import { providerColour, topRegions } from "../lib/charts/region-map";
import styles from "./dashboard.module.css";
import { useDashboardsApi } from "./use-dashboards-api";

const MAP_HEIGHT = 440;
const TOP = 6;
/** The brand palette as CSS variables, so the list follows the theme like the map does. */
const CSS_PALETTE = Array.from({ length: 8 }, (_, i) => `var(--chart-${i + 1})`);

const RegionMap = dynamic(() => import("./region-map"), {
  ssr: false,
  loading: () => <Skeleton height={MAP_HEIGHT} />,
});

function TopRegions({ rows }: { rows: RegionRow[] }) {
  const t = useTranslations("analytics.map");
  return (
    <div className={styles.heroSide}>
      <h3 className={styles.heroSideTitle}>{t("top")}</h3>
      <ol className={styles.heroList}>
        {topRegions(rows, TOP).map((row) => (
          <li key={`${row.region}-${row.provider}`} className={styles.heroItem}>
            <span className={styles.heroRegion}>{row.region}</span>
            <span className={styles.heroMeta}>
              {`${row.provider} · ${t("count", { count: row.deployments })}`}
            </span>
            <span className={styles.heroBar} aria-hidden>
              <span
                style={{
                  width: `${Math.round(row.share * 100)}%`,
                  background: providerColour(row.provider, CSS_PALETTE),
                }}
              />
            </span>
          </li>
        ))}
      </ol>
    </div>
  );
}

/** The overview's headline: where the workspace deploys, as a full-width world map with
 * the busiest regions ranked beside it. It sits above the board, so no layout loses it. */
export function RegionHero() {
  const t = useTranslations("analytics.map");
  const { deploymentRegions } = useDashboardsApi();
  const regions = useQuery({ queryKey: ["dashboard", "regions"], queryFn: deploymentRegions });
  const rows = regions.data ?? [];
  return (
    <Card className={styles.hero} role="group" aria-label={t("title")}>
      <h2 className={styles.cardTitle}>{t("title")}</h2>
      <div className={styles.heroBody}>
        <div className={styles.heroMap}>
          <RegionMap height={MAP_HEIGHT} />
        </div>
        {rows.length > 0 && <TopRegions rows={rows} />}
      </div>
    </Card>
  );
}
