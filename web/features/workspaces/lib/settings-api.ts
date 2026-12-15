import type { Locale } from "@/lib/locales";
import { pathKey } from "@/lib/path-id";
import { termBody, type ProjectTermSetting } from "./project-term";

type CloudView = "unified" | "per_provider";

async function send(ws: string, path: string, method: string, body: unknown): Promise<void> {
  const response = await fetch(`/api/api/v2/workspaces/${pathKey(ws)}${path}`, {
    method,
    credentials: "include",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) throw new Error(`HTTP_${response.status}`);
}

/** Workspace settings (owners and admins): the project term. */
export const saveProjectTerm = (ws: string, term: ProjectTermSetting) =>
  send(ws, "/settings", "PATCH", { project_term: termBody(term) });

/** Workspace settings (owners and admins): the members' default deployments view. */
export const saveWorkspaceView = (ws: string, view: CloudView) =>
  send(ws, "/settings", "PATCH", { cloud_view: view });

/** Workspace settings (owners and admins): the members' default language; null = browser's. */
export const saveWorkspaceLocale = (ws: string, locale: Locale | null) =>
  send(ws, "/settings", "PATCH", { locale });

/** The caller's own view here; null goes back to the workspace's. */
export const saveMyView = (ws: string, view: CloudView | null) =>
  send(ws, "/me/preferences", "PUT", { cloud_view: view });
