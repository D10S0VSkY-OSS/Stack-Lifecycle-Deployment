import type { ChartSpec, ChartTable } from "../contracts";
import type { Box } from "./nudge";

/** A proposed chart kept in this browser when the dashboards API is not there. */
export type LocalChart = { id: string; spec: ChartSpec; table: ChartTable };

const CHARTS_KEY = "sld:board:charts";
const LAYOUT_KEY = "sld:board:layout";
const MAX_LOCAL = 24;

function read<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

function write(key: string, value: unknown) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // private mode or full storage: the change lasts this page only
  }
}

export const localCharts = () => read<LocalChart[]>(CHARTS_KEY, []);

export function addLocalChart(spec: ChartSpec, table: ChartTable): LocalChart {
  const chart = { id: `local-${crypto.randomUUID()}`, spec, table };
  write(CHARTS_KEY, [...localCharts(), chart].slice(-MAX_LOCAL));
  return chart;
}

export function removeLocalChart(id: string) {
  write(
    CHARTS_KEY,
    localCharts().filter((chart) => chart.id !== id),
  );
}

export const savedLayout = () => read<Record<string, Box>>(LAYOUT_KEY, {});

export function saveLayout(boxes: Box[]) {
  write(LAYOUT_KEY, Object.fromEntries(boxes.map((box) => [box.i, box])));
}

/** Each item at its saved place, else its own; new ones go below everything else. */
export function placed(items: Box[], saved: Record<string, Box>): Box[] {
  const at = (box: Box) => saved[box.i] ?? box;
  let bottom = Math.max(0, ...items.map((box) => at(box).y + at(box).h));
  return items.map((box) => {
    if (saved[box.i]) return saved[box.i]!;
    if (box.y >= 0) return box;
    const next = { ...box, y: bottom };
    bottom += box.h;
    return next;
  });
}
