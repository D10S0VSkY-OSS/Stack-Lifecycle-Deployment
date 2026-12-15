"use client";

import { Button } from "@sld/ui";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import page from "@/features/appearance/ui/appearance.module.css";
import { useLocale, useTranslations } from "@/lib/i18n-client";
import { projectTerm, validTerm, type ProjectTermSetting } from "../lib/project-term";
import { saveProjectTerm } from "../lib/settings-api";
import { useWorkspaces, WORKSPACES_KEY, type Workspace } from "../lib/use-workspaces";
import { TermPicker } from "./term-picker";

function TermForm({ workspace }: { workspace: Workspace }) {
  const t = useTranslations("projectTerm.settings");
  const queryClient = useQueryClient();
  const { values: _, ...current } = projectTerm(workspace.project_term, useLocale());
  const [draft, setDraft] = useState<ProjectTermSetting>(current);
  const save = useMutation({
    mutationFn: () => saveProjectTerm(workspace.slug, draft),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: WORKSPACES_KEY }),
  });
  const valid = validTerm(draft);
  const status: Record<string, string> = { error: t("failed"), success: t("saved") };
  return (
    <form
      className={page.section}
      onSubmit={(e) => {
        e.preventDefault();
        if (valid) save.mutate();
      }}
    >
      <TermPicker name="project-term" onChange={setDraft} value={draft} />
      {!valid && <p className={page.help}>{t("invalid")}</p>}
      <div>
        <Button disabled={!valid || save.isPending} type="submit">
          {t("save")}
        </Button>
      </div>
      <p aria-live="polite" className={page.status} role="status">
        {status[save.status] ?? ""}
      </p>
    </form>
  );
}

/** Ajustes › Terminología: what this workspace calls its projects. */
export function TerminologySettings() {
  const t = useTranslations("projectTerm.settings");
  const { current } = useWorkspaces();
  return (
    <div className={page.page}>
      <header className={page.header}>
        <h2 className={page.title}>{t("title")}</h2>
        <p className={page.help}>{t("intro")}</p>
      </header>
      {current && <TermForm key={JSON.stringify(current.project_term)} workspace={current} />}
    </div>
  );
}
