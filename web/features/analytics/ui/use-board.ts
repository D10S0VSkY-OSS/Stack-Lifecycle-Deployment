"use client";

import { useDeployments } from "@/features/deployments/lib/use-deployments";
import { useStacks } from "@/features/stacks/lib/queries";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useDashboardsApi } from "./use-dashboards-api";
import type { ChartSpec, ChartTable, Dashboard } from "../contracts";
import type { ChartInput } from "../lib/chart-input";
import { defaultInsights } from "../lib/insights";
import {
  addLocalChart,
  localCharts,
  placed,
  removeLocalChart,
  savedLayout,
} from "../lib/local-board";
import type { Box } from "../lib/nudge";
import { tableInput } from "../lib/table-input";
import { useTranslations } from "@/lib/i18n-client";

export const boardKeys = {
  server: ["dashboard", "list"] as const,
  local: ["dashboard", "local"] as const,
  layout: ["dashboard", "layout"] as const,
};

/** One block of the board: drawn from rows we have, or from a saved query (`spec`). */
export type BoardItem = {
  id: string;
  title: string;
  box: Box;
  source: "insight" | "server" | "local";
  /** The server dashboard holding the chart, and whether the person may change it. */
  dashboardId?: string;
  editable?: boolean;
  input?: ChartInput;
  spec?: ChartSpec;
};

const UNPLACED = { x: 0, y: -1, w: 6, h: 4 };

function useBoardSources() {
  const deploys = useDeployments(false);
  const stacks = useStacks();
  const { listDashboards } = useDashboardsApi();
  const server = useQuery({ queryKey: boardKeys.server, queryFn: listDashboards, retry: false });
  const local = useQuery({ queryKey: boardKeys.local, queryFn: localCharts });
  const layout = useQuery({ queryKey: boardKeys.layout, queryFn: savedLayout });
  return { deploys, stacks, server, local, layout };
}

/** The overview's KPI row already shows the headline numbers: the seeded insight board's
 * single-number charts would only repeat them, so they are left out and the rest moves up. */
export function withoutSeededKpis(board: Dashboard): Dashboard {
  if (board.kind !== "insight") return board;
  const charts = board.charts.filter((chart) => chart.spec.type !== "kpi");
  const top = Math.min(...charts.map((chart) => chart.layout.y));
  return {
    ...board,
    charts: charts.map((chart) => ({ ...chart, layout: { ...chart.layout, y: chart.layout.y - top } })),
  };
}

/** Server charts: the insight board at its saved places, the others below it. */
function serverItems(boards: Dashboard[]): BoardItem[] {
  const insight = (board: Dashboard) => Number(board.kind === "insight");
  const ordered = [...boards].sort((a, b) => insight(b) - insight(a)).map(withoutSeededKpis);
  return ordered.flatMap((board) =>
    board.charts.map((chart) => ({
      id: chart.id,
      title: chart.spec.title,
      box: { i: chart.id, ...chart.layout, ...(board.kind === "insight" ? {} : { y: -1 }) },
      source: "server" as const,
      dashboardId: board.id,
      editable: board.editable,
      spec: chart.spec,
    })),
  );
}

/** The server's dashboards when there are any, else insights drawn from data we already
 * have; plus charts kept in this browser while the dashboards API is missing. */
export function useBoard() {
  const byTerm = useTranslations("projectTerm");
  const ta = useTranslations("analytics");
  const other = ta("other");
  const titles = {
    activity: ta("insights.activity"),
    actions: ta("insights.actions"),
    environments: ta("insights.environments"),
    iac: ta("insights.iac"),
  };
  const { deploys, stacks, server, local, layout } = useBoardSources();
  const saved = serverItems(server.data ?? []);
  const insights: BoardItem[] = saved.length
    ? []
    : defaultInsights(deploys.data ?? [], stacks.data ?? [], byTerm("byTerm"), titles).map((insight) => ({
        ...insight,
        title: insight.input.title,
        source: "insight",
      }));
  const kept: BoardItem[] = (local.data ?? []).map((chart) => ({
    id: chart.id,
    title: chart.spec.title,
    box: { i: chart.id, ...UNPLACED },
    source: "local",
    input: tableInput(chart.spec, chart.table, chart.spec.title, other),
  }));
  const items = [...insights, ...saved, ...kept];
  const boxes = placed(
    items.map((item) => item.box),
    layout.data ?? {},
  );
  return {
    loading: deploys.isLoading || stacks.isLoading || server.isLoading,
    items: items.map((item, index) => ({ ...item, box: boxes[index] ?? item.box })),
  };
}

/** The dashboard on screen (`?board=` of the overview), so proposals land where asked. */
const boardInUrl = () =>
  typeof window === "undefined" ? null : new URLSearchParams(window.location.search).get("board");

/** Where to see a chart once added: its dashboard, or the overview for local ones. */
export const boardHref = (id?: string | null) => (id ? `/?board=${encodeURIComponent(id)}` : "/");

/** A chart the assistant proposed goes to a server dashboard, or to this browser
 * when there is no dashboards API; either way the overview shows it next. */
export function useAddProposedChart() {
  const client = useQueryClient();
  const { listDashboards, addChartToServer } = useDashboardsApi();
  return useMutation({
    mutationFn: async ({ spec, table }: { spec: ChartSpec; table: ChartTable }) => {
      // Only a missing dashboards API keeps charts in this browser; a refusal is an error.
      const boards = await listDashboards().catch(() => null);
      if (!boards) return (addLocalChart(spec, table), null);
      return addChartToServer(spec, boardInUrl(), boards);
    },
    onSuccess: () => client.invalidateQueries({ queryKey: ["dashboard"] }),
  });
}

export function useRemoveChart() {
  const client = useQueryClient();
  const { removeServerChart } = useDashboardsApi();
  return useMutation({
    mutationFn: async (item: BoardItem) => {
      if (item.source === "local") removeLocalChart(item.id);
      if (item.source === "server" && item.dashboardId) {
        await removeServerChart(item.dashboardId, item.id);
      }
    },
    onSuccess: () => client.invalidateQueries({ queryKey: ["dashboard"] }),
  });
}
