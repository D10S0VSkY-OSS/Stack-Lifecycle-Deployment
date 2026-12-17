import { pathId, pathKey } from "@/lib/path-id";
import { projectSlugs } from "@/features/workspaces/lib/project-slugs";
import { sld, sldAll } from "@/lib/sld";
import { newIdempotencyKey } from "@/features/deployments/lib/runs-api";
import type { StackRecord, StackVariables } from "../types";

/** A stack as /api/v2 answers it: projects by id, none = every project. */
export interface StackV2 {
  id: string;
  name: string;
  git_repo: string;
  branch: string | null;
  project_path: string | null;
  iac_type: string | null;
  tf_version: string | null;
  engine_options: Record<string, unknown>;
  description: string | null;
  project_ids: string[];
  tags: string[] | null;
  icon_path: string | null;
  icon: string | null;
  requires_admin_approval: boolean;
  username: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface RepoBranches { default: string; branches: string[] }
export interface RepoTfvars { branch: string; path: string; files: string[] }
export interface EngineVersions { default: string; versions: string[] }
/** What the stack form infers from a repository (`/stack-source`). */
export interface SourceRefs { default: string; branches: string[]; tags: string[] }
export interface SourceStack {
  path: string;
  iac_type: string;
  /** Pinned in the repo, maybe a constraint ("~> 1.6"); "" = none. */
  version: string;
  /** Terragrunt only: the terraform pin. */
  tf_version: string;
  clouds: string[];
  pulumi_stacks: string[];
  runtime: string;
  suggested_name: string;
}
export interface SourceStacks { ref: string; stacks: SourceStack[] }

/** An application to create; no owner: the account of the GitHub token. */
export interface NewApp { template: string; name: string; owner: string; projects: string[] }

/** The v2 answer in the shape the stack screens read; projects shown by slug, "*" = all. */
export function toStack(row: StackV2, slugOf: Map<string, string>): StackRecord {
  const { name, project_ids, branch, description, tf_version, ...rest } = row;
  const squads = project_ids.map((id) => slugOf.get(id) ?? id);
  return {
    ...rest,
    id: Number(row.id),
    stack_name: name,
    branch: branch ?? "",
    description: description ?? "",
    tf_version: tf_version ?? "",
    squad_access: squads.length ? squads : ["*"],
  };
}

/** The form payload as a v2 body: name and projects ("*" = every one, sent as []); no rename. */
export function stackBody(payload: Record<string, unknown>, editing: boolean) {
  const { stack_name, squad_access, ...rest } = payload;
  const squads = (squad_access as string[] | undefined) ?? [];
  const projects = squads.includes("*") ? [] : squads;
  return { ...rest, projects, ...(editing ? {} : { name: stack_name }) };
}

/** Stacks of workspace `ws` in /api/v2. */
export function stacksApi(ws: string) {
  // Resolved per call: before the workspace loads, building the client must not throw.
  const base = () => `/api/v2/workspaces/${pathKey(ws)}`;
  const one = (id: number | string) => `${base()}/stacks/${pathId(id)}`;
  const slugs = () => projectSlugs(ws);
  const list = async () => {
    const [rows, slugOf] = await Promise.all([sldAll<StackV2>(`${base()}/stacks`), slugs()]);
    return rows.map((row) => toStack(row, slugOf));
  };
  const send = (method: string, path: string, body: unknown) =>
    sld<StackV2>(path, { method, body: JSON.stringify(body) });
  return {
    list,
    get: async (id: string) => {
      const [row, slugOf] = await Promise.all([sld<StackV2>(one(id)), slugs()]);
      return toStack(row, slugOf);
    },
    create: (payload: Record<string, unknown>) =>
      send("POST", `${base()}/stacks`, stackBody(payload, false)),
    createApp: (app: NewApp) =>
      sld<{ repository_url: string; stack: StackV2 }>(`${base()}/apps`, { method: "POST", body: JSON.stringify(app) }),
    update: (id: number, payload: Record<string, unknown>) => send("PATCH", one(id), stackBody(payload, true)),
    variables: (id: number | string) => sld<StackVariables>(`${one(id)}/variables`),
    /** Queues a static IaC scan (the admin's default scanner); one key per click. */
    scan: (id: number | string) =>
      sld(`${one(id)}/scans`, {
        method: "POST",
        headers: { "Idempotency-Key": newIdempotencyKey() },
        body: JSON.stringify({}),
      }),
    /** What a new deployment picks from the stack's repo (github.com or a GitLab integration). */
    branches: (id: number | string) => sld<RepoBranches>(`${one(id)}/branches`),
    tfvars: (id: number | string, branch: string, path: string) =>
      sld<RepoTfvars>(`${one(id)}/tfvars?${new URLSearchParams({ branch, path })}`),
    versions: (id: number | string) => sld<EngineVersions>(`${one(id)}/versions`),
    /** README.md of the stack's folder, read by the API with git (404: none). */
    readme: (id: number | string) => sld<{ markdown: string }>(`${one(id)}/readme`),
    sourceRefs: (repo: string) => sld<SourceRefs>(`${base()}/stack-source/refs?${new URLSearchParams({ repo_url: repo })}`),
    sourceStacks: (repo: string, ref: string) =>
      sld<SourceStacks>(`${base()}/stack-source/stacks?${new URLSearchParams({ repo_url: repo, ref })}`),
    engineVersions: (iacType: string, pin: string) =>
      sld<EngineVersions>(`${base()}/stack-source/versions?${new URLSearchParams({ iac_type: iacType, pin })}`),
    /** The screens name a stack; v2 deletes by id. */
    removeByName: async (name: string) => {
      const found = (await list()).find((s) => s.stack_name === name);
      if (found) await sld(one(found.id), { method: "DELETE" });
    },
  };
}
