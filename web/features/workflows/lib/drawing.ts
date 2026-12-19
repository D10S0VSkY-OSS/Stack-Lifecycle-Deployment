import type { NodeKind, NodeWhen, Steps } from "../types";
import { needsOf } from "./definition";

export const WIDTH = 448;
export const HEIGHT = 235;
const MARGIN = 34;
const MAX_TILE = 52;

export type DrawnStep = { key: string; kind: NodeKind; environment?: string; x: number; y: number };
export type DrawnLine = { id: string; path: string; when: NodeWhen };

/** A column per step of the longest way there; a cycle (not saved yet) stops at the first. */
function columnsOf(steps: Steps): string[][] {
  const depth = new Map<string, number>();
  const visit = (key: string): number => {
    const known = depth.get(key);
    if (known !== undefined) return known;
    depth.set(key, 0);
    const found = Math.max(-1, ...parentsOf(steps, key).map(visit)) + 1;
    depth.set(key, found);
    return found;
  };
  const columns: string[][] = [];
  for (const key of Object.keys(steps)) (columns[visit(key)] ??= []).push(key);
  const top = (key: string) => steps[key]?.position?.y ?? 0;
  return columns.filter(Boolean).map((c) => c.sort((a, b) => top(a) - top(b)));
}

const parentsOf = (steps: Steps, key: string) => needsOf(steps, key).filter((k) => k in steps);

/** The workflow's shape, centres in a WIDTH x HEIGHT picture: alone in its column a step
 *  stays level with what it follows; parallel ones share the height. */
export function drawing(steps: Steps) {
  const columns = columnsOf(steps);
  const rows = Math.max(1, ...columns.map((c) => c.length));
  const dx = Math.min(112, (WIDTH - 2 * MARGIN - MAX_TILE) / Math.max(1, columns.length - 1));
  const dy = Math.min(92, (HEIGHT - 20) / rows);
  const tile = Math.min(MAX_TILE, dx * 0.64, dy * 0.6);
  const placed = new Map<string, DrawnStep>();
  columns.forEach((column, c) =>
    column.forEach((key, r) => {
      const level = parentsOf(steps, key).map((p) => placed.get(p)?.y ?? HEIGHT / 2);
      const alone = level.length ? level.reduce((a, b) => a + b, 0) / level.length : HEIGHT / 2;
      placed.set(key, {
        key,
        kind: steps[key]?.kind ?? "stack",
        environment: steps[key]?.environment,
        x: WIDTH / 2 + (c - (columns.length - 1) / 2) * dx,
        y: column.length > 1 ? HEIGHT / 2 + (r - (column.length - 1) / 2) * dy : alone,
      });
    }),
  );
  const lines: DrawnLine[] = [...placed.values()].flatMap((to) =>
    parentsOf(steps, to.key).map((parent) => {
      const from = placed.get(parent)!;
      const [x1, x2] = [from.x + tile / 2 + 4, to.x - tile / 2 - 4];
      const bend = (x1 + x2) / 2;
      return {
        id: `${parent}-${to.key}`,
        path: `M${x1} ${from.y}C${bend} ${from.y} ${bend} ${to.y} ${x2} ${to.y}`,
        when: steps[to.key]?.when ?? "success",
      };
    }),
  );
  return { steps: [...placed.values()], lines, tile };
}
