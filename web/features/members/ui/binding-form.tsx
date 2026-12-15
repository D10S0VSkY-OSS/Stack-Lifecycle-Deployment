"use client";

import { useState } from "react";
import { Button, Label, Select } from "@sld/ui";
import { SegmentedControl } from "@sld/ui/segmented";
import { useEnvironments, useProjects } from "@/features/onboarding/lib/api";
import { useTranslations } from "@/lib/i18n-client";
import { useWorkspaceRoles, useWorkspaceWrite, type Member } from "../lib/api";

type Reach = "workspace" | "project" | "environment";
type Option = { id: string; name: string };

/** A labelled select whose first entry asks to choose. */
function Choice(props: {
  id: string;
  label: string;
  value: string;
  options: Option[];
  onChange: (value: string) => void;
}) {
  const t = useTranslations("members.binding");
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={props.id}>{props.label}</Label>
      <Select id={props.id} onChange={(e) => props.onChange(e.target.value)} value={props.value}>
        <option value="">{t("pick")}</option>
        {props.options.map((o) => (
          <option key={o.id} value={o.id}>
            {o.name}
          </option>
        ))}
      </Select>
    </div>
  );
}

/** A role for a member on the whole workspace, one project, or one environment of it. */
export function BindingForm({
  ws,
  member,
  onDone,
}: {
  ws: string;
  member: Member;
  onDone: () => void;
}) {
  const t = useTranslations("members.binding");
  const roles = useWorkspaceRoles(ws).data ?? [];
  const projects = useProjects(ws).data ?? [];
  const environments = useEnvironments(ws).data ?? [];
  const [role, setRole] = useState("");
  const [reach, setReach] = useState<Reach>("project");
  const [project, setProject] = useState("");
  const [environment, setEnvironment] = useState("");
  const write = useWorkspaceWrite(ws);
  const narrow = reach !== "workspace";
  const placed = reach === "environment";
  // An environment is shared by the workspace or belongs to one project.
  const envOptions = environments.filter((e) => !e.project_id || e.project_id === project);
  const nameOf = (list: Option[], id: string) => list.find((o) => o.id === id)?.name ?? "";
  const ready = role && (!narrow || project) && (!placed || environment);
  const save = () =>
    write.mutate(
      {
        method: "POST",
        path: `/members/${member.id}/bindings`,
        body: {
          role,
          project_id: narrow ? project : null,
          environment_id: placed ? environment : null,
        },
      },
      { onSuccess: onDone },
    );
  const summary = t(`summary.${reach}`, {
    name: member.username,
    project: nameOf(projects, project) || "…",
    environment: nameOf(environments, environment) || "…",
  });
  return (
    <div className="flex flex-col gap-3">
      <Choice
        id="b-role"
        label={t("role")}
        onChange={setRole}
        options={roles.map((r) => ({ id: r.id, name: r.name }))}
        value={role}
      />
      <div className="flex flex-col gap-1.5">
        <span className="text-sm font-medium">{t("where")}</span>
        <SegmentedControl
          label={t("where")}
          onChange={(id) => setReach(id as Reach)}
          options={(["workspace", "project", "environment"] as const).map((id) => ({
            id,
            label: t(`reach.${id}`),
          }))}
          value={reach}
        />
      </div>
      {narrow ? (
        <Choice
          id="b-project"
          label={t("project")}
          onChange={(id) => (setProject(id), setEnvironment(""))}
          options={projects}
          value={project}
        />
      ) : null}
      {placed ? (
        <Choice
          id="b-env"
          label={t("environment")}
          onChange={setEnvironment}
          options={envOptions}
          value={environment}
        />
      ) : null}
      <p className="text-sm text-muted-foreground" role="status">
        {summary}
      </p>
      {write.isError ? (
        <p className="text-sm text-destructive" role="alert">
          {write.error.message}
        </p>
      ) : null}
      <Button disabled={!ready || write.isPending} onClick={save}>
        {t("save")}
      </Button>
    </div>
  );
}
