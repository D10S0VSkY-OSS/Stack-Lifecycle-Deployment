"use client";

import { useStacks } from "@/features/stacks/lib/queries";
import { useDeployment } from "./use-deployments";
import { useEffect, useState } from "react";
import type { Deployment, Stack } from "@/lib/sld";
import type { DeploymentExtras } from "../types";
import type { NewDeployForm } from "./deploy-form";
import { isNumericId } from "@/lib/path-id";

export const EMPTY: NewDeployForm = {
  stack_name: "",
  name: "",
  squad: "",
  environment: "",
  stack_branch: "",
  project_path: "",
  tfvar_file: "",
  tf_version: "",
  tags: "",
  variables: "{}",
};

/** A clone starts from the source deployment's definition. */
function fromSource(source: Deployment & DeploymentExtras): NewDeployForm {
  return {
    stack_name: source.stack_name,
    name: `${source.name}-copy`,
    squad: source.squad,
    environment: source.environment_id ?? "",
    stack_branch: source.stack_branch ?? "",
    project_path: source.project_path ?? "",
    tfvar_file: source.tfvar_file ?? "",
    tf_version: source.tf_version ?? "",
    tags: (source.tags ?? []).join(", "),
    variables: JSON.stringify(source.variables ?? {}, null, 2),
  };
}

/** Picking a stack inherits its branch, path and (single) squad: without the path the
 *  worker plans the repo root and silently ends with 0 resources. */
function withStack(form: NewDeployForm, stack: Stack | undefined): NewDeployForm {
  const squad = stack?.squad_access.find((s) => s !== "*");
  return {
    ...form,
    stack_name: stack?.stack_name ?? "",
    variables: "{}",
    stack_branch: stack?.branch ?? "",
    project_path: stack?.project_path ?? "",
    squad: squad ?? form.squad,
  };
}

/** Form state of a new or cloned deployment, prefilled from ?from= or ?stack=. */
export function useNewDeploy(fromId: string | null, stackParam: string | null) {
  const [form, setForm] = useState<NewDeployForm>(EMPTY);
  const stacks = useStacks();
  const source = useDeployment(fromId, isNumericId(fromId));

  useEffect(() => {
    if (source.data) setForm(fromSource(source.data));
  }, [source.data]);
  useEffect(() => {
    const stack = stacks.data?.find((s) => s.stack_name === stackParam);
    if (stack && !fromId) setForm((f) => withStack(f, stack));
  }, [stacks.data, stackParam, fromId]);

  const set = (key: string, value: string) => {
    if (key === "stack_name") {
      setForm((f) => withStack(f, stacks.data?.find((s) => s.stack_name === value)));
      return;
    }
    setForm((f) => ({ ...f, [key]: value }));
  };
  const stackId = stacks.data?.find((s) => s.stack_name === form.stack_name)?.id;
  return { form, set, stacks: stacks.data ?? [], stackId };
}
