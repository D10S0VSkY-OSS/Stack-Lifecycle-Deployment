"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { sld } from "@/lib/sld";
import { pathKey } from "@/lib/path-id";

export type ProviderKey = "aws" | "azure" | "gcp" | "custom" | "ssh" | "kubernetes" | "vsphere";
export type Status = "pending" | "ready" | "no_access" | "unchecked";
export type BindingIn = { project?: string; all_projects?: boolean; environment?: string };
export type Binding = {
  project_id: string | null;
  all_projects: boolean;
  environment_id: string | null;
  legacy_id: number;
};
export type Account = {
  id: string;
  provider: ProviderKey;
  name: string;
  mode: "credentials" | "keyless";
  region: string | null;
  settings: Record<string, string | boolean>;
  credential_hints: Record<string, string>;
  variable_names: string[];
  has_secret: boolean;
  status: Status;
  reason: string | null;
  checked_at: string | null;
  bindings: Binding[];
};
export type ProviderCard = {
  key: ProviderKey;
  modes: Account["mode"][];
  settings: string[];
  credentials: string[];
  keyless: { issuer: string; audience: string; subject: string } | null;
  external_id: string | null;
  checkable?: boolean;
};
export type AccountCreate = {
  provider: ProviderKey;
  name: string;
  mode: Account["mode"];
  region?: string;
  settings: Record<string, string | boolean>;
  credentials: Record<string, string>;
  variables: Record<string, string>;
  bindings: BindingIn[];
};

const base = (ws: string) => `/api/v2/workspaces/${pathKey(ws)}`;
const key = (ws: string | undefined) => ["v2", ws, "cloud-accounts"] as const;

export function useCloudProviders(ws: string | undefined) {
  return useQuery({
    queryKey: ["v2", ws, "cloud-providers"],
    queryFn: () => sld<ProviderCard[]>(`${base(ws ?? "")}/cloud-providers`),
    enabled: Boolean(ws),
    staleTime: 60_000,
  });
}

/** Every account of the workspace; polls while a check is running. */
export function useCloudAccounts(ws: string | undefined) {
  return useQuery({
    queryKey: key(ws),
    queryFn: () => sld<{ items: Account[] }>(`${base(ws ?? "")}/cloud-accounts?limit=200`),
    enabled: Boolean(ws),
    select: (page) => page.items,
    refetchInterval: (query) =>
      query.state.data?.items.some((a) => a.status === "pending") ? 2_000 : false,
  });
}

type Write = { method: "POST" | "PUT" | "PATCH" | "DELETE"; path: string; body?: unknown };

/** Any write under /cloud-accounts; the list refreshes afterwards. */
export function useCloudAccountWrite<T = Account>(ws: string | undefined) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ method, path, body }: Write) =>
      sld<T>(`${base(ws ?? "")}/cloud-accounts${path}`, {
        method,
        body: body === undefined ? undefined : JSON.stringify(body),
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: key(ws) }),
  });
}

export const accountPath = (id: string, rest = "") => `/${pathKey(id)}${rest}`;

export const accountUrl = (ws: string, id: string) => `${base(ws)}/cloud-accounts${accountPath(id)}`;
