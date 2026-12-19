"use client";

import { useWorkflowsApi } from "../../lib/use-workflows-api";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { Button, Card } from "@sld/ui";
import { SegmentedControl } from "@sld/ui/segmented";
import { useProjects } from "@/features/onboarding/lib/api";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { addStep, connect, disconnect, removeStep, updateStep } from "../../lib/definition";
import { WORKFLOWS_KEY } from "../../lib/queries";
import { flowSteps } from "../../lib/step-view";
import type { NodeKind, Steps, WorkflowPayload } from "../../types";
import { SelectField, TextField } from "./field";
import { FlowCanvas, type CanvasEdits } from "./flow-canvas";
import { JsonPanel } from "./json-panel";
import { StageBoard } from "./stage-board";
import { StepInspector } from "./step-inspector";
import { StepPalette } from "./step-palette";
import { StepsList } from "./steps-list";

export interface EditorDraft {
  id?: number;
  name: string;
  squad: string;
  description: string;
  steps: Steps;
}

type View = "canvas" | "board" | "list" | "json";
const VIEWS: View[] = ["canvas", "board", "list", "json"];

function useSave(id: number | undefined) {
  const workflowsApi = useWorkflowsApi();
  const qc = useQueryClient();
  const router = useRouter();
  return useMutation({
    mutationFn: (p: WorkflowPayload) => (id ? workflowsApi.update(id, p) : workflowsApi.create(p)),
    onSuccess: (saved) => {
      void qc.invalidateQueries({ queryKey: WORKFLOWS_KEY });
      if (!id) router.replace(`/workflows/${String(saved.id)}`);
    },
  });
}

function useCanvasEdits(setSteps: (f: (s: Steps) => Steps) => void, select: (k: string | null) => void): CanvasEdits {
  return useMemo(
    () => ({
      onConnect: (from, to, when) => setSteps((s) => connect(s, from, to, when)),
      onDisconnect: (from, to) => setSteps((s) => disconnect(s, from, to)),
      onRemove: (key) => (setSteps((s) => removeStep(s, key)), select(null)),
      onMove: (key, position) => setSteps((s) => updateStep(s, key, { position })),
    }),
    [setSteps, select],
  );
}

/** The no-code builder: canvas, kanban, list and JSON views over one draft. */
export function EditorBody({ initial }: { initial: EditorDraft }) {
  const t = useTranslations("workflows");
  const [meta, setMeta] = useState({ name: initial.name, squad: initial.squad, description: initial.description });
  const [steps, setSteps] = useState<Steps>(initial.steps);
  const [view, setView] = useState<View>("canvas");
  const [selected, setSelected] = useState<string | null>(null);
  const save = useSave(initial.id);
  const projects = (useProjects(useWorkspaces().current?.slug).data ?? []).map((p) => ({ value: p.slug, label: p.name }));
  // A workflow of a project this person cannot list keeps it instead of showing blank.
  if (meta.squad && !projects.some((p) => p.value === meta.squad)) projects.push({ value: meta.squad, label: meta.squad });
  const edits = useCanvasEdits(setSteps, setSelected);
  const items = useMemo(() => flowSteps(steps), [steps]);
  const add = (kind: NodeKind) => {
    const next = addStep(steps, kind, selected ?? undefined, selected ? steps[selected]?.stage : undefined);
    setSteps(next.steps);
    setSelected(next.key);
  };
  const submit = () => save.mutate({ ...meta, name: meta.name.trim(), squad: meta.squad.trim(), definition: { environments: steps } });
  const field = (key: keyof typeof meta) => (value: string) => setMeta((m) => ({ ...m, [key]: value }));
  const VIEW_BODY: Record<View, () => React.ReactNode> = {
    canvas: () => <FlowCanvas edits={edits} items={items} onSelect={setSelected} selected={selected} />,
    board: () => <StageBoard onChange={setSteps} onSelect={setSelected} steps={steps} />,
    list: () => <StepsList onSelect={setSelected} selected={selected} steps={steps} />,
    json: () => <JsonPanel onApply={(s) => (setSteps(s), setView("canvas"))} steps={steps} />,
  };
  return (
    <div className="flex flex-col gap-4">
      <Card className="grid gap-3 p-4 sm:grid-cols-[1fr_1fr_2fr_auto] sm:items-end">
        <TextField id="wf-name" label={t("name")} onChange={field("name")} value={meta.name} />
        <SelectField id="wf-squad" label={t("squad")} onChange={field("squad")} options={projects} placeholder="—" value={meta.squad} />
        <TextField id="wf-desc" label={t("description")} onChange={field("description")} value={meta.description} />
        <Button disabled={save.isPending || !meta.name.trim() || !meta.squad.trim()} onClick={submit}>{t("save")}</Button>
      </Card>
      {save.error ? <p className="text-sm text-destructive" role="alert">{t("invalid")} {String((save.error as Error).message)}</p> : null}
      {save.isSuccess ? <p className="text-sm" role="status">{t("saved")}</p> : null}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <StepPalette onAdd={add} />
        <SegmentedControl label={t("views")} onChange={(v) => setView(v as View)} options={VIEWS.map((v) => ({ id: v, label: t(`view.${v}`) }))} value={view} />
      </div>
      <div className={selected ? "grid gap-4 lg:grid-cols-[minmax(0,1fr)_320px]" : "grid gap-4"}>
        <div className="min-w-0">{VIEW_BODY[view]()}</div>
        <StepInspector onChange={setSteps} onRemove={edits.onRemove} stepKey={selected} steps={steps} />
      </div>
    </div>
  );
}
