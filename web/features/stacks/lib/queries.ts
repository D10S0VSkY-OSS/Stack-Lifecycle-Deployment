"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { knownRef, readableRepo } from "./source-inference";
import { stacksApi } from "./stacks-v2";

/** The stacks client of the active workspace. */
function useStacksApi() {
  const ws = useWorkspaces().current?.slug ?? "";
  return { ws, api: stacksApi(ws) };
}

export function useStacks() {
  const { ws, api } = useStacksApi();
  return useQuery({ queryKey: ["stacks", ws], queryFn: api.list, enabled: Boolean(ws) });
}

export function useStack(id: string) {
  const { ws, api } = useStacksApi();
  return useQuery({ queryKey: ["stack", id], queryFn: () => api.get(id), enabled: Boolean(ws) });
}

/** Variables a stack declares (sensitive defaults masked), found by its name. */
export function useStackVariables(name: string | undefined) {
  const { ws, api } = useStacksApi();
  const id = useStacks().data?.find((s) => s.stack_name === name)?.id;
  return useQuery({
    queryKey: ["stack-variables", ws, name],
    queryFn: () => api.variables(id ?? 0),
    enabled: Boolean(ws) && id !== undefined,
  });
}

/** Refreshes the list and one stack after any write. */
function useInvalidate() {
  const qc = useQueryClient();
  return () => {
    void qc.invalidateQueries({ queryKey: ["stacks"] });
    void qc.invalidateQueries({ queryKey: ["stack"] });
  };
}

export function useCreateStack(onDone: () => void) {
  const invalidate = useInvalidate();
  const { api } = useStacksApi();
  return useMutation({
    mutationFn: (payload: Record<string, unknown>) => api.create(payload),
    onSuccess: () => {
      onDone();
      invalidate();
    },
  });
}

/** A new application: its repository and, registered, its stack. */
export function useCreateApp(onDone: (stackName: string) => void) {
  const invalidate = useInvalidate();
  const { api } = useStacksApi();
  return useMutation({
    mutationFn: api.createApp,
    onSuccess: (made) => onDone(made.stack.name),
    onSettled: invalidate,
  });
}

/** PATCH is a full replace (the API re-syncs git), so it is also the resync action. */
export function useUpdateStack(onDone: () => void) {
  const invalidate = useInvalidate();
  const { api } = useStacksApi();
  return useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: Record<string, unknown> }) => api.update(id, payload),
    onSuccess: () => {
      onDone();
      invalidate();
    },
  });
}

export function useDeleteStack(onDone: () => void) {
  const invalidate = useInvalidate();
  const { api } = useStacksApi();
  return useMutation({
    mutationFn: (name: string) => api.removeByName(name),
    onSuccess: () => {
      onDone();
      invalidate();
    },
  });
}

export function useIacScan() {
  const { api } = useStacksApi();
  return useMutation({ mutationFn: (id: number) => api.scan(id) });
}

// GitHub allows 60 unauthenticated calls an hour: cache for a while and never retry.
const REPO_CACHE = { staleTime: 5 * 60_000, retry: false } as const;

/** Branches, tfvars and engine versions of a stack, for the deployment forms. */
export function useStackRepo(id: number | undefined, branch: string, path: string) {
  const { ws, api } = useStacksApi();
  const on = Boolean(ws && id);
  const key = (what: string, ...rest: string[]) => ["stack-repo", ws, id, what, ...rest];
  return {
    branches: useQuery({ queryKey: key("branches"), queryFn: () => api.branches(id!), enabled: on, ...REPO_CACHE }),
    tfvars: useQuery({
      queryKey: key("tfvars", branch, path),
      queryFn: () => api.tfvars(id!, branch, path),
      enabled: on && Boolean(branch),
      ...REPO_CACHE,
    }),
    versions: useQuery({ queryKey: key("versions"), queryFn: () => api.versions(id!), enabled: on, ...REPO_CACHE }),
  };
}

/** The stack's README; a clone per read on the API side, so cached and never retried. */
export function useStackReadme(id: number) {
  const { ws, api } = useStacksApi();
  return useQuery({
    queryKey: ["stack-readme", ws, id],
    queryFn: () => api.readme(id),
    enabled: Boolean(ws),
    ...REPO_CACHE,
  });
}

/** Refs and IaC folders of a repository, for the stack form. Only a readable URL and
 *  an advertised ref are sent, so a bad value never errors. */
export function useRepoSource(repo: string, ref: string) {
  const { ws, api } = useStacksApi();
  const on = Boolean(ws) && readableRepo(repo);
  const refs = useQuery({
    queryKey: ["stack-source", ws, repo, "refs"],
    queryFn: () => api.sourceRefs(repo),
    enabled: on,
    ...REPO_CACHE,
  });
  const stacks = useQuery({
    queryKey: ["stack-source", ws, repo, "stacks", ref],
    queryFn: () => api.sourceStacks(repo, ref),
    enabled: on && knownRef(refs.data, ref),
    ...REPO_CACHE,
  });
  return { refs, stacks };
}

/** An engine's releases, newest first, with `pin` resolved as the default. */
export function useEngineVersions(iacType: string, pin: string) {
  const { ws, api } = useStacksApi();
  return useQuery({
    queryKey: ["engine-versions", ws, iacType, pin],
    queryFn: () => api.engineVersions(iacType, pin),
    enabled: Boolean(ws && iacType),
    ...REPO_CACHE,
  });
}
