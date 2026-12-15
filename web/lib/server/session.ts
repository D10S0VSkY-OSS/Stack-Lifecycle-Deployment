import { cookies } from "next/headers";
import {
  cookieOptions,
  languageHeader,
  safeReturnPath,
  SLD_TOKEN_COOKIE,
  SLD_WORKSPACE_COOKIE,
} from "./bff";

export type WorkspaceItem = {
  id: string;
  slug: string;
  name: string;
  project_term?: { key: string; singular: string; plural: string; gender: "m" | "f" };
  effective_locale?: string;
};

/** A call to the API with this token; null when the API is not configured or refuses. */
export async function apiJson<T>(path: string, token: string, init: RequestInit = {}) {
  const base = process.env.API_BASE_URL;
  if (!base) return null;
  const response = await fetch(new URL(path, base), {
    ...init,
    headers: { ...init.headers, ...(await languageHeader()), authorization: `Bearer ${token}` },
    cache: "no-store",
  });
  return response.ok ? ((await response.json()) as T) : null;
}

/** The workspaces of the signed-in person (first page: 200 is plenty for a switcher). */
export async function listWorkspaces(token: string): Promise<WorkspaceItem[] | null> {
  const page = await apiJson<{ items: WorkspaceItem[] }>("/api/v2/workspaces?limit=200", token);
  return page?.items ?? null;
}

/** The cookie's workspace if the person still belongs to it, else the first one. */
export function activeOf(workspaces: WorkspaceItem[], slug: string | undefined) {
  return workspaces.find((w) => w.slug === slug) ?? workspaces[0] ?? null;
}

export async function setActiveWorkspace(slug: string) {
  (await cookies()).set(SLD_WORKSPACE_COOKIE, slug, cookieOptions());
}

/** After sign-in: keep the session, pick a workspace, or send a newcomer to onboarding. */
export async function startSession(token: string, returnTo: string | null): Promise<string> {
  const jar = await cookies();
  jar.set(SLD_TOKEN_COOKIE, token, cookieOptions());
  const workspaces = (await listWorkspaces(token)) ?? [];
  const active = activeOf(workspaces, jar.get(SLD_WORKSPACE_COOKIE)?.value);
  if (!active) {
    jar.delete(SLD_WORKSPACE_COOKIE);
    // An invited newcomer goes to the invitation, not to create a workspace of their own.
    const back = safeReturnPath(returnTo);
    return back.startsWith("/invitations/") ? back : "/onboarding";
  }
  jar.set(SLD_WORKSPACE_COOKIE, active.slug, cookieOptions());
  return safeReturnPath(returnTo);
}
