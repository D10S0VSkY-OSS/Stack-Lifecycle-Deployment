"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { useDeployLog } from "@/features/deploy-logs/lib/use-deploy-log";
import { stageOf } from "@/features/deployments/lib/stage";
import { environmentsFor } from "@/features/deployments/ui/place-fields";
import { useEnvironments, useProjects } from "@/features/onboarding/lib/api";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { createApi } from "../lib/api";
import { saveAndPlan, useJob } from "../lib/flow";
import { boxes, type Proposal, type Values } from "../lib/proposal";

const POLL_MS = 3_000;

const only = <T>(list: T[]): T | undefined => (list.length === 1 ? list[0] : undefined);

/** The repository of the workspace for new stacks (null: none chosen). */
export function useMonorepo() {
  const ws = useWorkspaces().current?.slug ?? "";
  return useQuery({
    queryKey: ["v2", ws, "stack-monorepo"],
    queryFn: () => createApi(ws).monorepo(),
    enabled: Boolean(ws),
  });
}

/** Where it goes: what was proposed if it exists, else the only place there is, else the
 *  person picks. */
function usePlace(proposal: Proposal) {
  const ws = useWorkspaces().current?.slug;
  const projects = useProjects(ws);
  const environments = useEnvironments(ws);
  const [chosen, choose] = useState<{ project?: string; environment?: string }>({});
  const project =
    projects.data?.find((p) => [p.slug, p.id].includes(chosen.project ?? proposal.project ?? "")) ??
    (chosen.project === undefined ? only(projects.data ?? []) : undefined);
  const offered = environmentsFor(environments.data ?? [], project?.id);
  const wanted = chosen.environment ?? proposal.environment ?? "";
  const environment =
    offered.find((e) => [e.id, e.slug].includes(wanted)) ??
    (chosen.environment === undefined ? only(offered) : undefined);
  return {
    ready: projects.isSuccess && environments.isSuccess,
    project: project?.slug ?? "",
    environment: environment?.id ?? "",
    pick: (key: "squad" | "environment", value: string) =>
      choose(
        key === "squad" ? { project: value, environment: "" } : { ...chosen, environment: value },
      ),
  };
}

/** A proposal and everything that has happened to it, read from SLD itself. */
export function useCreation(proposal: Proposal) {
  const ws = useWorkspaces().current?.slug ?? "";
  const api = useMemo(() => createApi(ws), [ws]);
  const queries = useQueryClient();
  const job = useJob(proposal.stack_name);
  const place = usePlace(proposal);
  const monorepo = useMonorepo();
  const [values, setValues] = useState<Values>(job?.values ?? {});
  const empty = boxes(proposal);
  const filled = empty.every((box) => box.optional || values[box.name]?.trim());
  const key = useMemo(() => ["v2", ws, "created", proposal.stack_name], [ws, proposal.stack_name]);
  const found = useQuery({
    queryKey: key,
    queryFn: () => api.deployments(proposal.stack_name),
    enabled: Boolean(ws),
    refetchInterval: POLL_MS,
  });
  const deploy = found.data?.[0];
  const { log, state } = useDeployLog(deploy?.task_id ?? undefined);
  const refresh = () => queries.invalidateQueries({ queryKey: key });
  const start = () => void saveAndPlan(proposal, place, api, refresh, values);
  const stage = deploy ? stageOf(state, deploy.action) : undefined;
  // Without a job this is an old conversation: what SLD has of it, or a proposal to review.
  const status = job?.status ?? (deploy ? ("sent" as const) : ("review" as const));

  const known = place.ready && monorepo.isSuccess && found.isSuccess;
  const placed = Boolean(place.project && place.environment);
  // Kiboop goes as far as the plan by itself only with official modules and for something
  // that does not exist yet; a person looks first at anything else.
  const alone =
    proposal.official && placed && filled && Boolean(monorepo.data?.git_repo) && !deploy;
  const decided = useRef<Proposal | null>(null);
  const latest = useRef(start);
  latest.current = start;
  useEffect(() => {
    if (!known || job?.status !== "review" || decided.current === job.proposal) return;
    decided.current = job.proposal;
    if (alone) latest.current();
  }, [known, alone, job]);

  return {
    api,
    job,
    place,
    placed,
    empty,
    filled,
    values,
    type: (name: string, value: string) => setValues((v) => ({ ...v, [name]: value })),
    monorepo: monorepo.data?.git_repo,
    monorepoKnown: monorepo.isSuccess,
    deploy,
    log,
    stage,
    status,
    start,
    refresh,
  };
}
export type Creation = ReturnType<typeof useCreation>;
