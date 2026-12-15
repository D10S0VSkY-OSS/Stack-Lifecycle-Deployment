"use client";

import { Select } from "@sld/ui";
import { useEnvironments, useProjects, type Environment } from "@/features/onboarding/lib/api";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { FormField } from "./form-field";

/** Environments a deployment of `projectId` can use: shared ones and the project's own. */
export const environmentsFor = (all: Environment[], projectId: string | undefined) =>
  all.filter((e) => e.project_id === null || e.project_id === projectId);

/** Project (by slug) and environment (by id) of the workspace, as v2 expects them. */
export function usePlaces(projectSlug: string, environmentId: string) {
  const ws = useWorkspaces().current?.slug;
  const projects = useProjects(ws).data ?? [];
  const project = projects.find((p) => p.slug === projectSlug);
  const environments = environmentsFor(useEnvironments(ws).data ?? [], project?.id);
  const environment = environments.find((e) => e.id === environmentId);
  return { projects, environments, environmentSlug: environment?.slug ?? "" };
}

export function PlaceFields(props: {
  squad: string;
  environment: string;
  errors: Record<string, string>;
  onChange: (key: "squad" | "environment", value: string) => void;
}) {
  const t = useTranslations("deploys");
  const { projects, environments } = usePlaces(props.squad, props.environment);
  const error = (key: string) => (props.errors[key] ? t(`errors.${props.errors[key]}`) : undefined);
  return (
    <>
      <FormField error={error("squad")} id="d-squad" label={t("fields.project")}>
        <Select id="d-squad" onChange={(e) => props.onChange("squad", e.target.value)} value={props.squad}>
          <option value="">{t("fields.pickProject")}</option>
          {projects.map((p) => (
            <option key={p.id} value={p.slug}>{p.name}</option>
          ))}
        </Select>
      </FormField>
      <FormField error={error("environment")} id="d-environment" label={t("fields.environment")}>
        <Select id="d-environment" onChange={(e) => props.onChange("environment", e.target.value)} value={props.environment}>
          <option value="">{t("fields.pickEnvironment")}</option>
          {environments.map((e) => (
            <option key={e.id} value={e.id}>{e.name}</option>
          ))}
        </Select>
      </FormField>
    </>
  );
}
