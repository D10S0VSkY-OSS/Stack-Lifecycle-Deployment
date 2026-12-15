"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Label, Select } from "@sld/ui";
import { Dialog } from "@sld/ui/dialog";
import { useProjects } from "@/features/onboarding/lib/api";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { MAX_IMPORT_BYTES, payloadFromImport } from "../../lib/payload";
import { WORKFLOWS_KEY } from "../../lib/queries";
import { useWorkflowsApi } from "../../lib/use-workflows-api";
import type { WorkflowPayload } from "../../types";
import { DropZone } from "./drop-zone";

function useImport(onDone: () => void, setError: (message: string | null) => void) {
  const workflowsApi = useWorkflowsApi();
  const t = useTranslations("workflowList");
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (p: WorkflowPayload) => workflowsApi.create(p),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: WORKFLOWS_KEY });
      onDone();
    },
    onError: (e) => setError(t("importFailed", { error: String(e) })),
  });
}

/** Import an exported JSON/YAML workflow into a project of the active workspace. */
export function ImportDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const t = useTranslations("workflowList");
  const tw = useTranslations("workflows");
  const common = useTranslations("common");
  const projects = useProjects(useWorkspaces().current?.slug).data ?? [];
  const [chosen, setChosen] = useState("");
  const [error, setError] = useState<string | null>(null);
  const project = chosen || projects[0]?.slug || "";
  const close = () => {
    setError(null);
    onClose();
  };
  const create = useImport(close, setError);
  const onFile = async (file: File) => {
    setError(null);
    if (!project) return setError(t("importNeedsProject"));
    if (file.size > MAX_IMPORT_BYTES) return setError(tw("importTooLarge"));
    const result = payloadFromImport(await file.text(), project);
    if (result.payload) create.mutate(result.payload);
    else setError(tw(result.error));
  };
  return (
    <Dialog closeLabel={common("close")} onClose={close} open={open} title={t("importTitle")}>
      <div className="flex flex-col gap-4">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="wf-import-project">{t("importProject")}</Label>
          <Select
            aria-describedby="wf-import-project-hint"
            disabled={!projects.length}
            id="wf-import-project"
            onChange={(e) => setChosen(e.target.value)}
            value={project}
          >
            {projects.map((p) => (
              <option key={p.id} value={p.slug}>
                {p.name}
              </option>
            ))}
          </Select>
          <p className="m-0 text-xs text-muted-foreground" id="wf-import-project-hint">
            {projects.length ? t("importProjectHint") : t("noProjects")}
          </p>
        </div>
        <DropZone disabled={create.isPending} onFile={(file) => void onFile(file)} />
        {create.isPending ? (
          <p className="m-0 text-sm" role="status">
            {t("importing")}
          </p>
        ) : null}
        {error ? (
          <p className="m-0 text-sm text-destructive" role="alert">
            {error}
          </p>
        ) : null}
      </div>
    </Dialog>
  );
}
