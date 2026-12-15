"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Button, Card, Input, Label } from "@sld/ui";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { useCreateProject, useProjects } from "../lib/api";
import { DEFAULT_ENVIRONMENTS, EnvironmentChips } from "./environment-chips";

/** Step 2: first project and its environments (shared by every project). */
export function FirstProjectForm() {
  const t = useTranslations("onboarding.project");
  const skip = useTranslations("onboarding");
  const router = useRouter();
  const ws = useWorkspaces().current?.slug;
  const projects = useProjects(ws).data ?? [];
  const create = useCreateProject(ws);
  const [name, setName] = useState("");
  const [environments, setEnvironments] = useState(DEFAULT_ENVIRONMENTS);
  const finish = () => router.push("/onboarding/cloud");
  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    create.mutate({ name: name.trim(), environments }, { onSuccess: finish });
  };
  return (
    <Card className="flex flex-col gap-4 p-6">
      {projects.length ? (
        <p className="text-sm text-muted-foreground">
          {t("existing", { names: projects.map((p) => p.name).join(", ") })}
        </p>
      ) : null}
      <form className="flex flex-col gap-4" onSubmit={submit}>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="project-name">{t("name")}</Label>
          <Input
            autoFocus
            id="project-name"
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
        <div className="flex flex-wrap items-center gap-3">
          <Button disabled={!ws || !name.trim() || create.isPending} type="submit" variant="cta">
            {t("create")}
          </Button>
          <Button onClick={finish} type="button" variant="ghost">
            {projects.length ? t("finish") : skip("skip")}
          </Button>
        </div>
      </form>
    </Card>
  );
}
