/**
 * Pages of this app the assistant may open, mirroring `ROUTES` in sld-mcp/ui_actions.py.
 * `{id}` is a numeric id (`isNumericId`), `{key}` a path key (`isPathKey`). A test checks
 * each route has its page.
 */
import { isNumericId, isPathKey } from "@/lib/path-id";

export const APP_ROUTES = [
  "/", "/account", "/activity", "/clusters", "/finops", "/integrations", "/providers",
  "/policies", "/roles", "/settings", "/settings/appearance", "/settings/terminology",
  "/settings/views", "/users", "/users/pending",
  "/deploys", "/deploys/new", "/deploys/outputs", "/deploys/{id}",
  "/stacks", "/stacks/import", "/stacks/{id}", "/stacks/{id}/import-infra",
  "/schedules", "/schedules/{id}", "/scans", "/scans/{id}", "/tasks", "/tasks/{key}",
  "/workflows", "/workflows/new", "/workflows/{id}", "/workflows/runs/{id}", "/members",
  "/webhooks", "/create", "/blueprints", "/blueprints/{key}",
] as const; // prettier-ignore

/** Query keys the board filters and the deployment panels read. */
const QUERY_KEYS = new Set([
  "q",
  "env",
  "squad",
  "status",
  "view",
  "drift",
  "approval",
  "panel",
  "cloud",
  "engine",
]);
const MAX_VALUE = 200;
const SEGMENT: Record<string, (value: string) => boolean> = {
  "{id}": isNumericId,
  "{key}": isPathKey,
};

const split = (path: string) => path.split("/").filter(Boolean);

function knownPath(path: string): boolean {
  if (!path.startsWith("/") || path.startsWith("//")) return false;
  const parts = split(path);
  return APP_ROUTES.some((route) => {
    const pattern = split(route);
    return (
      pattern.length === parts.length &&
      pattern.every(
        (piece, i) => SEGMENT[piece]?.(parts[i]) ?? piece === parts[i],
      )
    );
  });
}

function cleanQuery(query: string): string | null {
  const params = new URLSearchParams(query);
  for (const [key, value] of params) {
    if (
      !QUERY_KEYS.has(key) ||
      value.length > MAX_VALUE ||
      /[\u0000-\u001f]/.test(value)
    )
      return null;
  }
  return params.toString();
}

/** The in-app href for `target`, or null when it is not a known page of this app. */
export function appHref(target: string): string | null {
  const [path = "", query = "", ...rest] = target.split("?");
  if (rest.length || target.includes("#") || !knownPath(path)) return null;
  const search = cleanQuery(query);
  if (search === null) return null;
  const clean = `/${split(path).join("/")}`;
  return search ? `${clean}?${search}` : clean;
}

export type BoardQuery = {
  status?: string;
  environment?: string;
  query?: string;
  cloud?: string;
  engine?: string;
};

/** The deployments board filtered like `ui_filter_deployments` builds it. */
export function boardPath({ status, environment, query, cloud, engine }: BoardQuery): string {
  const entries = Object.entries({ status, env: environment, q: query, cloud, engine });
  const search = new URLSearchParams(entries.filter((e): e is [string, string] => Boolean(e[1])));
  return search.size ? `/deploys?${search}` : "/deploys";
}

/** A deployment with one panel open, like `ui_open_panel` builds it. */
export const panelPath = (deployId: number, panel: string) => `/deploys/${deployId}?panel=${panel}`;
