"use client";

import { useState } from "react";
import { Trash2, X } from "lucide-react";
import { Badge, Button, Card, Input, Label, Select } from "@sld/ui";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { SldError } from "@/lib/sld";
import {
  useCreateEnvironment,
  useCreateProject,
  useDeleteScope,
  useEnvironments,
  useProjects,
  type Environment,
} from "../lib/api";
import { slugFrom } from "../lib/slug";
import { DEFAULT_ENVIRONMENTS, EnvironmentChips } from "./environment-chips";

type Doomed = { kind: "projects" | "environments"; id: string; name: string };

function Chips({ items, onDelete }: { items: Environment[]; onDelete?: (e: Environment) => void }) {
  const t = useTranslations("onboarding.projects");
  return (
    <ul className="flex list-none flex-wrap gap-1.5 p-0">
      {items.map((e) => (
        <li key={e.id}>
          <Badge className="gap-1" variant="secondary">
            {e.name}
            {onDelete ? (
              <button
                aria-label={t("deleteNamed", { name: e.name })}
                className="rounded focus-visible:outline-2"
                onClick={() => onDelete(e)}
                type="button"
              >
                <X aria-hidden size={12} />
              </button>
            ) : null}
          </Badge>
        </li>
      ))}
    </ul>
  );
}

function NewProject({ ws }: { ws: string | undefined }) {
  const t = useTranslations("onboarding.project");
  const create = useCreateProject(ws);
  const [name, setName] = useState("");
  const [environments, setEnvironments] = useState(DEFAULT_ENVIRONMENTS);
  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    create.mutate({ name: name.trim(), environments }, { onSuccess: () => setName("") });
  };
  return (
    <form className="flex flex-col gap-4" onSubmit={submit}>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="new-project-name">{t("name")}</Label>
        <Input
          id="new-project-name"
          maxLength={200}
          onChange={(e) => setName(e.target.value)}
          placeholder={t("namePlaceholder")}
          required
          value={name}
        />
      </div>
      <fieldset className="flex flex-col gap-1.5">
        <legend className="sld-label mb-1.5">{t("environments")}</legend>
        <EnvironmentChips onChange={setEnvironments} values={environments} />
      </fieldset>
      {create.isError ? (
        <p className="text-sm text-destructive" role="alert">
          {t("failed")}
        </p>
      ) : null}
      <Button className="self-start" disabled={!ws || !name.trim() || create.isPending} type="submit" variant="cta">
        {t("create")}
      </Button>
    </form>
  );
}

const SHARED = "";

function NewEnvironment({ ws, projects }: { ws: string | undefined; projects: { id: string; name: string }[] }) {
  const t = useTranslations("onboarding.projects");
  const create = useCreateEnvironment(ws);
  const [name, setName] = useState("");
  const [project, setProject] = useState(SHARED);
  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    create.mutate({ name: slugFrom(name), project: project || undefined }, { onSuccess: () => setName("") });
  };
  const taken = create.error instanceof SldError && create.error.status === 409;
  return (
    <form className="grid items-end gap-3 sm:grid-cols-[1fr_1fr_auto]" onSubmit={submit}>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="new-env-name">{t("envName")}</Label>
        <Input id="new-env-name" maxLength={40} onChange={(e) => setName(e.target.value)} required value={name} />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="new-env-scope">{t("envScope")}</Label>
        <Select id="new-env-scope" onChange={(e) => setProject(e.target.value)} value={project}>
          <option value={SHARED}>{t("shared")}</option>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>{p.name}</option>
          ))}
        </Select>
      </div>
      <Button disabled={!ws || !slugFrom(name) || create.isPending} type="submit" variant="outline">
        {t("addEnvironment")}
      </Button>
      {create.isError ? (
        <p className="text-sm text-destructive sm:col-span-3" role="alert">
          {taken ? t("envTaken") : t("envFailed")}
        </p>
      ) : null}
    </form>
  );
}

/** Settings tab: the workspace's projects and environments, and adding new ones. */
export function ProjectsSettings() {
  const t = useTranslations("onboarding.projects");
  const common = useTranslations("common");
  const can = usePermissions();
  const ws = useWorkspaces().current?.slug;
  const projects = useProjects(ws).data ?? [];
  const environments = useEnvironments(ws).data ?? [];
  const shared = environments.filter((e) => !e.project_id);
  const remove = useDeleteScope(ws);
  const [doomed, setDoomed] = useState<Doomed | null>(null);
  const canEnv = can({ permission: "environments:write", workspace: true });
  const dropEnv = canEnv
    ? (e: Environment) => (remove.reset(), setDoomed({ kind: "environments", id: e.id, name: e.name }))
    : undefined;
  const inUse = remove.error instanceof SldError && remove.error.status === 409;
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm text-muted-foreground">{t("intro")}</p>
      <Card className="flex flex-col gap-3 p-6">
        <h2 className="text-base font-semibold text-foreground">{t("list")}</h2>
        <div className="flex flex-col gap-1.5">
          <span className="sld-label">{t("shared")}</span>
          {shared.length ? <Chips items={shared} onDelete={dropEnv} /> : <p className="text-sm text-muted-foreground">{t("none")}</p>}
        </div>
        {projects.length ? (
          <ul className="flex list-none flex-col divide-y divide-border p-0">
            {projects.map((p) => (
              <li className="flex flex-wrap items-center gap-3 py-2" key={p.id}>
                <span className="font-medium text-foreground">{p.name}</span>
                <Chips items={environments.filter((e) => e.project_id === p.id)} onDelete={dropEnv} />
                <Button
                  aria-label={t("deleteNamed", { name: p.name })}
                  className="ms-auto"
                  onClick={() => (remove.reset(), setDoomed({ kind: "projects", id: p.id, name: p.name }))}
                  size="sm"
                  variant="ghost"
                >
                  <Trash2 aria-hidden size={14} />
                </Button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">{t("empty")}</p>
        )}
        {remove.isError && !doomed ? (
          <p className="text-sm text-destructive" role="alert">
            {inUse ? t("inUse") : t("deleteFailed")}
          </p>
        ) : null}
      </Card>
      <ConfirmDialog
        cancelLabel={common("cancel")}
        confirmLabel={common("delete")}
        onCancel={() => setDoomed(null)}
        onConfirm={() => doomed && remove.mutate(doomed, { onSettled: () => setDoomed(null) })}
        open={Boolean(doomed)}
        pending={remove.isPending}
        title={t("deleteNamed", { name: doomed?.name ?? "" })}
      >
        {t("deleteBody")}
      </ConfirmDialog>
      <Card className="flex flex-col gap-3 p-6">
        <h2 className="text-base font-semibold text-foreground">{t("newProject")}</h2>
        <NewProject ws={ws} />
      </Card>
      {can({ permission: "environments:write", workspace: true }) ? (
        <Card className="flex flex-col gap-3 p-6">
          <h2 className="text-base font-semibold text-foreground">{t("newEnvironment")}</h2>
          <NewEnvironment projects={projects} ws={ws} />
        </Card>
      ) : null}
    </div>
  );
}
