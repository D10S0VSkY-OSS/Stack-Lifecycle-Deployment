import { pathId, pathKey } from "@/lib/path-id";
import { sld, sldAll } from "@/lib/sld";
import type { Integration } from "../types";
import { integrationPayload, type IntegrationForm } from "./forms";

/** An integration as /api/v2 answers it; token and extra values never come back. */
export interface IntegrationV2 {
  id: string;
  name: string;
  provider: string;
  base_url: string | null;
  username: string | null;
  projects: string[];
  has_token: boolean;
  extra_keys: string[];
}

export const toIntegration = (row: IntegrationV2): Integration => ({
  id: Number(row.id),
  name: row.name,
  provider: row.provider,
  base_url: row.base_url,
  username: row.username,
  squad: row.projects,
  has_token: row.has_token,
  token: "",
});

/** The form as a v2 body: projects for squads ("*" = every one, sent as []), no provider on edits. */
export function integrationBody(form: IntegrationForm, editing: boolean) {
  const { squad, provider, ...rest } = integrationPayload(form, editing);
  const projects = squad.includes("*") ? [] : squad;
  return { ...rest, projects, ...(editing ? {} : { provider }) };
}

/** Workspace-wide integrations of `ws` (integrations:read|write). */
export function integrationsApi(ws: string) {
  // Resolved per call: before the workspace loads, building the client must not throw.
  const base = () => `/api/v2/workspaces/${pathKey(ws)}/integrations`;
  const one = (id: number) => `${base()}/${pathId(id)}`;
  return {
    list: async () => (await sldAll<IntegrationV2>(base())).map(toIntegration),
    save: (integration: Integration | null, form: IntegrationForm) => {
      const body = JSON.stringify(integrationBody(form, Boolean(integration)));
      return integration ? sld(one(integration.id), { method: "PATCH", body }) : sld(base(), { method: "POST", body });
    },
    check: (id: number) => sld<{ ok: boolean; detail?: string | null }>(`${one(id)}/checks`, { method: "POST" }),
    remove: (id: number) => sld(one(id), { method: "DELETE" }),
  };
}
