"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { sld, sldAll } from "@/lib/sld";
import { pathKey } from "@/lib/path-id";
import { WORKSPACES_KEY, type Workspace } from "@/features/workspaces/lib/use-workspaces";

export type Project = { id: string; slug: string; squad: string; name: string };
export type Environment = { id: string; slug: string; name: string; project_id: string | null };

const v2 = (ws: string, rest: string) => `/api/v2/workspaces/${pathKey(ws)}${rest}`;

/** Create a workspace (the caller becomes its owner) and make it the active one. */
export function useCreateWorkspace() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: { name: string; slug: string; project_term: object }) => {
      const created = await sld<Workspace>("/api/v2/workspaces", {
        method: "POST",
        body: JSON.stringify(body),
      });
      await fetch("/api/session/workspaces", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ slug: created.slug }),
      });
      return created;
    },
    onSuccess: () => queryClient.resetQueries({ queryKey: WORKSPACES_KEY }),
  });
}

export function useProjects(ws: string | undefined) {
  return useQuery({
    queryKey: ["v2", ws, "projects"],
    queryFn: () => sldAll<Project>(v2(ws ?? "", "/projects")),
    enabled: Boolean(ws),
  });
}

export function useEnvironments(ws: string | undefined) {
  return useQuery({
    queryKey: ["v2", ws, "environments"],
    queryFn: () => sldAll<Environment>(v2(ws ?? "", "/environments")),
    enabled: Boolean(ws),
  });
}

/** A project plus the shared environments it is missing (existing ones are kept). */
export function useCreateProject(ws: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ name, environments }: { name: string; environments: string[] }) => {
      await sld(v2(ws ?? "", "/projects"), { method: "POST", body: JSON.stringify({ name }) });
      const existing = await sldAll<Environment>(v2(ws ?? "", "/environments"));
      const have = new Set(existing.filter((e) => !e.project_id).map((e) => e.slug));
      for (const env of environments.filter((e) => !have.has(e))) {
        await sld(v2(ws ?? "", "/environments"), {
          method: "POST",
          body: JSON.stringify({ name: env }),
        });
      }
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["v2", ws] }),
  });
}

/** One environment, shared by every project or only for `project` (id). */
export function useCreateEnvironment(ws: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ name, project }: { name: string; project?: string }) =>
      sld(v2(ws ?? "", "/environments"), {
        method: "POST",
        body: JSON.stringify(project ? { name, project } : { name }),
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["v2", ws] }),
  });
}

/** Delete a project or an environment; the API refuses (409) while something uses it. */
export function useDeleteScope(ws: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ kind, id }: { kind: "projects" | "environments"; id: string }) =>
      sld(v2(ws ?? "", `/${kind}/${encodeURIComponent(id)}`), { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["v2", ws] }),
  });
}
