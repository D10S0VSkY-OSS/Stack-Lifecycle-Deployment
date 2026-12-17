"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { pathKey } from "@/lib/path-id";
import { sld, sldAll } from "@/lib/sld";
import { useInfiniteList } from "@/lib/use-infinite-list";

export type Binding = {
  id: string;
  role_id: string;
  role_key: string;
  project_id: string | null;
  environment_id: string | null;
};
export type Member = {
  id: string;
  user_id: string;
  username: string;
  email: string;
  is_owner: boolean;
  bindings: Binding[];
};
export type Role = {
  id: string;
  key: string;
  name: string;
  description: string | null;
  permissions: string[];
  is_system: boolean;
};
export type RoleBody = {
  key?: string;
  name: string;
  description?: string | null;
  permissions: string[];
};

export const wsPath = (ws: string, rest: string) => `/api/v2/workspaces/${pathKey(ws)}${rest}`;

function useList<T>(ws: string | undefined, rest: string) {
  return useQuery({
    queryKey: ["v2", ws, rest],
    queryFn: () => sldAll<T>(wsPath(ws ?? "", rest)),
    enabled: Boolean(ws),
  });
}

export const useMembers = (ws?: string) =>
  useInfiniteList<Member>(["v2", ws, "/members"], ws ? wsPath(ws, "/members") : "", (m) => m, { enabled: Boolean(ws) });
export const useWorkspaceRoles = (ws?: string) => useList<Role>(ws, "/roles");

export function usePermissions(ws?: string) {
  return useQuery({
    queryKey: ["v2", ws, "/permissions"],
    queryFn: () => sld<{ items: string[] }>(wsPath(ws ?? "", "/permissions")),
    enabled: Boolean(ws),
    select: (body) => body.items,
  });
}

/** Any write under the workspace, then refresh what it shows. */
export function useWorkspaceWrite<T = unknown>(ws?: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ method, path, body }: { method: string; path: string; body?: unknown }) =>
      sld<T>(wsPath(ws ?? "", path), {
        method,
        body: body === undefined ? undefined : JSON.stringify(body),
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["v2", ws] }),
  });
}

/** Permissions grouped by resource ("deployments:apply" → "deployments"). */
export function groupPermissions(permissions: string[]): [string, string[]][] {
  const groups = new Map<string, string[]>();
  for (const permission of permissions) {
    const resource = permission.split(":")[0] ?? permission;
    groups.set(resource, [...(groups.get(resource) ?? []), permission]);
  }
  return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b));
}
