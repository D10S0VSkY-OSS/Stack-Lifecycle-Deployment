"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { sld } from "@/lib/sld";
import { pathKey } from "@/lib/path-id";
import { WORKSPACES_KEY, type Workspace } from "@/features/workspaces/lib/use-workspaces";

type Page<T> = { items: T[] };
export type Project = { id: string; slug: string; name: string };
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
    queryFn: () => sld<Page<Project>>(v2(ws ?? "", "/projects?limit=200")),
    enabled: Boolean(ws),
    select: (page) => page.items,
  });
}

export function useEnvironments(ws: string | undefined) {
  return useQuery({
    queryKey: ["v2", ws, "environments"],
    queryFn: () => sld<Page<Environment>>(v2(ws ?? "", "/environments?limit=200")),
    enabled: Boolean(ws),
    select: (page) => page.items,
  });
}

/** A project plus the shared environments it is missing (existing ones are kept). */
export function useCreateProject(ws: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ name, environments }: { name: string; environments: string[] }) => {
      await sld(v2(ws ?? "", "/projects"), { method: "POST", body: JSON.stringify({ name }) });
      const existing = await sld<Page<Environment>>(v2(ws ?? "", "/environments?limit=200"));
      const have = new Set(existing.items.filter((e) => !e.project_id).map((e) => e.slug));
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
