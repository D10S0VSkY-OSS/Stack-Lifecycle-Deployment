"use client";

import { useEffect, useRef } from "react";
import type { Deployment } from "@/lib/sld";
import type { DeploymentExtras } from "../types";
import { useDeployments } from "./use-deployments";
import { nameTaken, nextName, suggestName, tagSuggestions } from "./deploy-inference";

/** Tags already used by the workspace's deployments you can see. */
export function useTagSuggestions(): string[] {
  // The v2 adapter fills DeploymentExtras (tags among them) on every row.
  const deploys = (useDeployments(false).data ?? []) as (Deployment & DeploymentExtras)[];
  return tagSuggestions(deploys);
}

type Place = { name: string; stack_name: string; squad: string };

/** Keeps `name` on `stack-environment` until the user types another one, and says
 *  whether a visible deployment already holds it (null: not enough to tell yet). */
export function useSuggestedName(form: Place, environmentSlug: string, setName: (name: string) => void) {
  const deploys = useDeployments(false).data;
  const suggestion = form.stack_name ? suggestName(form.stack_name, environmentSlug) : "";
  const last = useRef("");
  useEffect(() => {
    const next = nextName(form.name, last.current, suggestion);
    last.current = suggestion;
    if (next !== form.name) setName(next);
  }, [suggestion, form.name, setName]);
  if (!deploys || !form.name || !form.stack_name || !form.squad || !environmentSlug) return null;
  return nameTaken(deploys, { ...form, environment: environmentSlug });
}
