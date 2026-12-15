/**
 * Changes the assistant asks for on the Overview (the insight board on the home page):
 * parsed from a UI action, then saved through the v2 dashboards API with the person's
 * own session. The MCP tool already checked them; they are checked again here.
 */
import { ChartSpecSchema, type ChartSpec, type Dashboard, type DashboardChart } from "../contracts";
import type { DashboardsApi } from "../api";
import { isChartColor } from "./chart-color";
import type { Box } from "./nudge";

export type OverviewChange =
  | { kind: "add"; spec: ChartSpec }
  | { kind: "remove"; chart: string }
  | { kind: "move"; chart: string; position: number }
  | { kind: "color"; chart: string; color: string | null };

type Payload = Record<string, unknown>;
const COLUMNS = 12;
const chartId = (value: unknown) =>
  typeof value === "string" && /^[A-Za-z0-9_-]{1,32}$/.test(value) ? value : null;

const PARSERS: Record<string, (payload: Payload) => OverviewChange | null> = {
  overview_add_chart: (p) => {
    const spec = ChartSpecSchema.safeParse(p.spec);
    return spec.success && spec.data.type !== "kpi" ? { kind: "add", spec: spec.data } : null;
  },
  overview_remove_chart: (p) => {
    const chart = chartId(p.chart);
    return chart ? { kind: "remove", chart } : null;
  },
  overview_move_chart: (p) => {
    const chart = chartId(p.chart);
    const ok = chart && Number.isInteger(p.position) && Number(p.position) >= 1;
    return ok ? { kind: "move", chart, position: Number(p.position) } : null;
  },
  overview_color_chart: (p) => {
    const chart = chartId(p.chart);
    const color = p.color == null ? null : isChartColor(p.color) ? p.color : undefined;
    return chart && color !== undefined ? { kind: "color", chart, color } : null;
  },
};

export const OVERVIEW_ACTIONS = Object.keys(PARSERS);

export function parseOverviewChange(payload: Payload): OverviewChange | null {
  const name = String(payload.action ?? "");
  return Object.hasOwn(PARSERS, name) ? PARSERS[name]!(payload) : null;
}

/** The board's charts as the home page lists them: KPIs left out, top to bottom. */
export function shownCharts(board: Dashboard): DashboardChart[] {
  return board.charts
    .filter((chart) => chart.spec.type !== "kpi")
    .sort((a, b) => a.layout.y - b.layout.y || a.layout.x - b.layout.x);
}

/** Every chart laid out again in `order`, left to right, keeping each one's size. */
export function reflow(order: DashboardChart[]): Box[] {
  const boxes: Box[] = [];
  let x = 0;
  let y = 0;
  let rowHeight = 0;
  for (const { id, layout } of order) {
    const w = Math.min(layout.w, COLUMNS);
    if (x + w > COLUMNS) [x, y, rowHeight] = [0, y + rowHeight, 0];
    boxes.push({ i: id, x, y, w, h: layout.h });
    [x, rowHeight] = [x + w, Math.max(rowHeight, layout.h)];
  }
  return boxes;
}

/** `chart` moved to `position` (1 = first) among the shown charts; KPIs stay on top. */
export function moved(board: Dashboard, chart: DashboardChart, position: number): Box[] {
  const rest = shownCharts(board).filter((item) => item.id !== chart.id);
  rest.splice(Math.min(position, rest.length + 1) - 1, 0, chart);
  const kpis = board.charts.filter((item) => item.spec.type === "kpi");
  const top = Math.max(0, ...kpis.map((kpi) => kpi.layout.y + kpi.layout.h));
  return reflow(rest).map((box) => ({ ...box, y: box.y + top }));
}

function recoloured(spec: ChartSpec, color: string | null): ChartSpec {
  const { color: _old, ...options } = spec.options;
  return { ...spec, options: color ? { ...options, color } : options };
}

function found(board: Dashboard, id: string): DashboardChart {
  const chart = board.charts.find((item) => item.id === id);
  if (!chart) throw new Error(`chart ${id} is not on the Overview`);
  return chart;
}

/** Puts the change back; every change the assistant makes comes with one. */
export type Undo = () => Promise<void>;

/** Dropping a chart waits for the person's click; other changes apply at once, with undo. */
export const needsConfirmation = (change: OverviewChange) => change.kind === "remove";

const boxesOf = (board: Dashboard): Box[] =>
  board.charts.map((chart) => ({ i: chart.id, ...chart.layout }));

/** Saves one change on `board` (one chart per change), with the calls the manual controls
 * make; returns how to undo it from the state `board` had before. */
export async function applyOverviewChange(
  api: DashboardsApi,
  board: Dashboard,
  change: OverviewChange,
): Promise<Undo> {
  if (change.kind === "add") {
    const made = await api.addChart(board.id, change.spec);
    return () => api.removeServerChart(board.id, made.id);
  }
  const chart = found(board, change.chart);
  if (change.kind === "remove") {
    await api.removeServerChart(board.id, chart.id);
    return async () => {
      const again = await api.addChart(board.id, chart.spec);
      await api.placeServerCharts(board.id, [{ i: again.id, ...chart.layout }]);
    };
  }
  if (change.kind === "color") {
    await api.updateChart(board.id, chart.id, recoloured(chart.spec, change.color));
    return () => api.updateChart(board.id, chart.id, chart.spec);
  }
  const before = boxesOf(board);
  await api.placeServerCharts(board.id, moved(board, chart, change.position));
  return () => api.placeServerCharts(board.id, before);
}
