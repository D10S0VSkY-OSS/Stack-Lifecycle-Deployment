"use client";

import { useSyncExternalStore } from "react";
import type { CreateApi, Place } from "./api";
import { fill, type Proposal, type Values } from "./proposal";
import type { Situation } from "./steps";

/** One proposal on its way. Kept out of React so leaving the page does not cut it. */
export type Job = {
  proposal: Proposal;
  /** What the person typed in the proposal's empty variables; kept for a second try. */
  values: Values;
  status: Situation["status"];
  error: string | null;
  reviewUrl: string;
};

let jobs: ReadonlyMap<string, Job> = new Map();
let latest: string | null = null;
const listeners = new Set<() => void>();

function set(job: Job) {
  jobs = new Map(jobs).set(job.proposal.stack_name, job);
  listeners.forEach((tell) => tell());
}

/** A proposal that just arrived: what it replaces is forgotten, its deployment is not. */
export function propose(proposal: Proposal) {
  latest = proposal.stack_name;
  const current = jobs.get(proposal.stack_name);
  // The same proposal again, already on its way: starting over would lose its place.
  const same = JSON.stringify(current?.proposal.spec) === JSON.stringify(proposal.spec);
  if (current && same && current.status !== "review" && !current.error) return set(current);
  set({ proposal, values: {}, status: "review", error: null, reviewUrl: "" });
}

const problem = (error: unknown) => (error instanceof Error ? error.message : String(error));

/** Saves the stack and calculates its changes; it ends there. Twice does nothing. */
export async function saveAndPlan(
  proposal: Proposal,
  place: Place,
  api: CreateApi,
  refresh: () => Promise<unknown>,
  values: Values = {},
) {
  const current = jobs.get(proposal.stack_name);
  if (current && !current.error && (current.status === "saving" || current.status === "planning"))
    return;
  let job: Job = { proposal, values, status: "saving", error: null, reviewUrl: "" };
  set(job);
  try {
    const saved = await api.save(fill(proposal, values), place.project);
    set((job = { ...job, status: "planning", reviewUrl: saved.review_url }));
    await api.plan(proposal, place);
    await refresh(); // the run is on screen before the job says so
    set({ ...job, status: "sent" });
  } catch (error) {
    set({ ...job, error: problem(error) });
  }
}

const subscribe = (listener: () => void) => (
  listeners.add(listener),
  () => void listeners.delete(listener)
);

export function useJob(stackName: string): Job | undefined {
  return useSyncExternalStore(
    subscribe,
    () => jobs.get(stackName),
    () => undefined,
  );
}

/** The last proposal of this visit, for the page that shows one at a time. */
export function useLatestProposal(): Proposal | undefined {
  const read = () => (latest ? jobs.get(latest)?.proposal : undefined);
  return useSyncExternalStore(subscribe, read, () => undefined);
}
