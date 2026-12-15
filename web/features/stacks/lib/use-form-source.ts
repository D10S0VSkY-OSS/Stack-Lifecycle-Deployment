"use client";

import { useEffect, useState, type Dispatch, type SetStateAction } from "react";
import { useEngineVersions, useRepoSource, useStacks } from "./queries";
import { applySourceStack, commonBackendUrl } from "./source-inference";
import type { StackForm } from "./stack-payload";
import type { SourceStack } from "./stacks-v2";

/** The stack form's link to its repository. The repo is read once the user commits
 *  it (blur or Enter), never half typed. Inference follows the user's own changes
 *  (repo, folder, engine) and never runs on its own, so opening an edit changes nothing. */
export function useFormSource(form: StackForm, setForm: Dispatch<SetStateAction<StackForm>>, creating: boolean) {
  const [repo, setRepo] = useState(form.git_repo.trim());
  const [picked, setPicked] = useState<SourceStack | undefined>();
  const [followBranch, setFollowBranch] = useState(false);
  const [followVersion, setFollowVersion] = useState(false);
  const { refs, stacks } = useRepoSource(repo, form.branch);
  const found = stacks.data?.stacks ?? [];
  // The folder in use: the one picked, else the stored path's (read only, on edit).
  const current = picked ?? found.find((s) => s.path === form.project_path);
  const pin = current?.iac_type === form.iac_type ? current.version : "";
  const versions = useEngineVersions(form.iac_type, pin);
  const backendUrl = commonBackendUrl(useStacks().data);

  useEffect(() => {
    if (!followBranch || !refs.data) return;
    setFollowBranch(false);
    const branch = refs.data.default;
    if (branch) setForm((f) => ({ ...f, branch }));
  }, [refs.data, followBranch, setForm]);

  useEffect(() => {
    if (!followVersion || !versions.data) return;
    setFollowVersion(false);
    const version = versions.data.default;
    if (version) setForm((f) => ({ ...f, tf_version: version }));
  }, [versions.data, followVersion, setForm]);

  return {
    queries: { refs, stacks, versions },
    current,
    /** Pulumi option suggestions: the folder's stacks, the workspace's backend. */
    suggestions: { stack: current?.pulumi_stacks ?? [], backend_url: [backendUrl].filter(Boolean) },
    onRepo: (value: string) => setForm((f) => ({ ...f, git_repo: value })),
    /** The typed repo is final: read it and take its default branch. */
    commitRepo: () => {
      const next = form.git_repo.trim();
      if (next === repo) return;
      setRepo(next);
      setPicked(undefined);
      setFollowBranch(true);
    },
    onPath: (value: string) => {
      const stack = found.find((s) => s.path === value);
      const ctx = { creating, backendUrl };
      const names = found.map((s) => s.suggested_name);
      setForm((f) => (stack ? applySourceStack(f, stack, ctx, names) : { ...f, project_path: value }));
      setPicked(stack);
      if (stack) setFollowVersion(true);
    },
    onEngine: (iacType: string) => {
      setForm((f) => ({ ...f, iac_type: iacType, engine_options: "{}" }));
      setFollowVersion(true);
    },
  };
}

export type FormSource = ReturnType<typeof useFormSource>;
