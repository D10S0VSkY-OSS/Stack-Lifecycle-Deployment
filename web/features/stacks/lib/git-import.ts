import { pathKey } from "@/lib/path-id";
import { sld } from "@/lib/sld";
import type { DiscoveredStack, GitRepo, GitRepoListing, GitTree, Integration } from "../types";
import { IAC_TYPES } from "./engine-options";

/** Default stack name for a discovered folder: `<repo>_<path>`, API-safe. */
export function suggestName(repoUrl: string, path: string): string {
  const repo = (repoUrl.split("/").pop() || "repo").replace(/\.git$/, "");
  const leaf = path ? path.replace(/\//g, "_") : "root";
  return `${repo}_${leaf}`.replace(/[^A-Za-z0-9_-]/g, "_").slice(0, 100);
}

/** A repo URL without scheme, host and `.git`: `owner/repo` (scp-style `git@host:` too). */
export const shortRepo = (repoUrl: string): string =>
  repoUrl.replace(/\.git$/, "").replace(/^[a-z][\w+.-]*:\/\/[^/]+\/|^[^@/\s]+@[^:/\s]+:/i, "") || repoUrl;

/** One row of the discovery table, editable before it is registered. */
export interface ImportRow {
  path: string;
  stack_name: string;
  iac_type: string;
  selected: boolean;
}

export function rowsFromTree(tree: GitTree): ImportRow[] {
  return tree.stacks.map((s: DiscoveredStack) => ({
    path: s.path,
    stack_name: suggestName(tree.repo_url, s.path),
    iac_type: (IAC_TYPES as readonly string[]).includes(s.iac_type) ? s.iac_type : "terraform",
    selected: true,
  }));
}

/** Stack form payload for a discovered folder, with the dashboard's import defaults. */
export function registerPayload(row: ImportRow, repoUrl: string, branch: string) {
  return {
    stack_name: row.stack_name.replace(/\s/g, ""),
    git_repo: repoUrl.trim(),
    branch: branch.trim() || "main",
    squad_access: ["*"],
    iac_type: row.iac_type,
    tf_version: "1.6.5",
    project_path: row.path,
    description: "Imported from Git",
    icon_path: "",
  };
}

export type GitProvider = "github" | "gitlab";
export const GIT_PROVIDERS: readonly GitProvider[] = ["github", "gitlab"];

export const gitlabIntegrations = (items: Integration[] | undefined) =>
  (items ?? []).filter((i) => i.provider === "gitlab");

/** github.com repositories are GitHub's; any other host is a GitLab one. */
export function providerOf(repoUrl: string): GitProvider {
  try {
    return new URL(repoUrl).hostname.toLowerCase() === "github.com" ? "github" : "gitlab";
  } catch {
    return "gitlab";
  }
}

/** Git discovery of workspace `ws` (/api/v2): repositories of a namespace, IaC folders. */
export function gitImportApi(ws: string) {
  const base = () => `/api/v2/workspaces/${pathKey(ws)}`;
  return {
    repos: async (provider: GitProvider, host: string, namespace: string, pattern: string): Promise<GitRepoListing> => {
      const query = new URLSearchParams({ provider, namespace: namespace.trim() });
      if (host && provider === "gitlab") query.set("host", host);
      if (pattern.trim()) query.set("pattern", pattern.trim());
      const repos = await sld<GitRepo[]>(`${base()}/git-repos?${query.toString()}`);
      return { host: host || (provider === "github" ? "github.com" : "gitlab.com"), namespace, has_token: false, repos };
    },
    tree: (repoUrl: string, branch: string) => {
      const query = new URLSearchParams({ provider: providerOf(repoUrl), repo_url: repoUrl, branch: branch || "main" });
      return sld<GitTree>(`${base()}/git-trees?${query.toString()}`);
    },
  };
}
