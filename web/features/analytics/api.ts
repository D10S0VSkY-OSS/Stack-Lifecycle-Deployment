import { z } from "zod";
import { translate } from "@/lib/i18n";
import { pathKey } from "@/lib/path-id";
import { sld, sldAll } from "@/lib/sld";
import {
  ChartSpecSchema,
  ChartTableSchema,
  DashboardSchema,
  RegionsSchema,
  type ChartSpec,
  type Dashboard,
} from "./contracts";
import type { Box } from "./lib/nudge";

/** Paths of the dashboards of workspace `ws` in /api/v2. */
function paths(ws: string) {
  const list = `/api/v2/workspaces/${pathKey(ws)}/dashboards`;
  const one = (id: string) => `${list}/${pathKey(id)}`;
  return {
    list,
    data: `${list}/chart-data`,
    one,
    charts: (id: string) => `${one(id)}/charts`,
    chart: (id: string, chartId: string) => `${one(id)}/charts/${pathKey(chartId)}`,
    layout: (id: string) => `${one(id)}/layout`,
    regions: `/api/v2/workspaces/${pathKey(ws)}/deployment-regions`,
  };
}

const json = (value: unknown) => JSON.stringify(value);

/** Dashboards of workspace `ws`: boards, their charts and the rows behind each chart. */
export function dashboardsApi(ws: string, boardName = translate("analytics.boards.defaultName")) {
  // Resolved per call: before the workspace loads, building the client must not throw.
  const at = () => paths(ws);

  /** Every dashboard the person can see; throws without a dashboards API. */
  const listDashboards = async (): Promise<Dashboard[]> =>
    z.array(DashboardSchema).parse(await sldAll(at().list));

  /** `project` (slug) it belongs to; default: the person's first one. */
  const createDashboard = async (name: string, project?: string): Promise<Dashboard> => {
    const body = json({ name, ...(project ? { project } : {}) });
    return DashboardSchema.parse(await sld(at().list, { method: "POST", body }));
  };

  const renameDashboard = async (id: string, name: string) => {
    await sld(at().one(id), { method: "PATCH", body: json({ name }) });
  };

  const deleteDashboard = async (id: string) => {
    await sld(at().one(id), { method: "DELETE" });
  };

  const addChart = async (dashboardId: string, spec: ChartSpec): Promise<{ id: string }> => {
    const body = json(ChartSpecSchema.parse(spec));
    const made = await sld<{ id: string }>(at().charts(dashboardId), { method: "POST", body });
    return { id: String(made.id) };
  };

  /** Saves where each server chart sits; best effort, the browser keeps its own copy. */
  const placeServerCharts = async (dashboardId: string, boxes: Box[]) => {
    const layouts = Object.fromEntries(boxes.map(({ i, ...box }) => [i, box]));
    await sld(at().layout(dashboardId), { method: "PUT", body: json({ layouts }) });
  };

  /** A copy in the same project: same charts at the same places. Not atomic: a failed
   * step deletes the half-made copy. */
  const duplicateDashboard = async (board: Dashboard, name: string): Promise<Dashboard> => {
    // Same project as the source, unless that is the everyone-board (non-admins could not).
    const copy = await createDashboard(name, board.squad === "*" ? undefined : board.squad);
    try {
      const boxes: Box[] = [];
      for (const chart of board.charts) {
        const made = await addChart(copy.id, chart.spec);
        boxes.push({ i: made.id, ...chart.layout });
      }
      if (boxes.length) await placeServerCharts(copy.id, boxes);
      return copy;
    } catch (error) {
      await deleteDashboard(copy.id).catch(() => null);
      throw error;
    }
  };

  return {
    listDashboards,
    createDashboard,
    renameDashboard,
    deleteDashboard,
    duplicateDashboard,
    addChart,
    placeServerCharts,
    updateChart: async (dashboardId: string, chartId: string, spec: ChartSpec) => {
      const body = json(ChartSpecSchema.parse(spec));
      await sld(at().chart(dashboardId, chartId), { method: "PUT", body });
    },
    /** Rows of a saved chart; the API runs its query again on every draw. */
    chartData: async (spec: ChartSpec) => {
      const body = json({ spec: ChartSpecSchema.parse(spec) });
      return ChartTableSchema.parse(await sld(at().data, { method: "POST", body }));
    },
    /** Adds a chart to a dashboard the person may change, on the server. */
    addChartToServer: async (spec: ChartSpec, wanted: string | null, all: Dashboard[]) => {
      const board = await writableDashboard(wanted, all, () => createDashboard(boardName));
      await addChart(board.id, spec);
      return board;
    },
    /** What the world map draws: deployments by region and provider. */
    deploymentRegions: async () => RegionsSchema.parse(await sld(at().regions)).items,
    removeServerChart: async (dashboardId: string, chartId: string) => {
      await sld(at().chart(dashboardId, chartId), { method: "DELETE" });
    },
  };
}

export type DashboardsApi = ReturnType<typeof dashboardsApi>;

/** Where proposed charts go: the wanted board if the person may change it, else the
 * first editable one that is not the shared insights board, else a new one. */
async function writableDashboard(
  wanted: string | null,
  all: Dashboard[],
  create: () => Promise<Dashboard>,
): Promise<Dashboard> {
  const boards = all.filter((board) => board.editable);
  const found =
    boards.find((board) => board.id === wanted) ?? boards.find((board) => board.kind !== "insight");
  return found ?? create();
}
