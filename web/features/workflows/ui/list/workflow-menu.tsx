"use client";

import { Copy, Download, FileSearch, FolderOpen, Play, Trash2, Undo2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { downloadText } from "@/lib/csv";
import { useTranslations } from "@/lib/i18n-client";
import { exportFilename, exportShape } from "../../lib/payload";
import { toYaml } from "../../lib/yaml";
import type { WorkflowDef } from "../../types";
import { OverflowMenu, type MenuItem } from "./overflow-menu";
import { useWorkflowMutations } from "./use-workflow-mutations";

type Danger = "destroy" | "delete" | null;
const ICON = { "aria-hidden": true, size: 15 } as const;

function useMenuItems(
  workflow: WorkflowDef,
  ask: (d: Danger) => void,
  m: ReturnType<typeof useWorkflowMutations>,
) {
  const t = useTranslations("workflowList");
  const router = useRouter();
  const busy = m.launch.isPending;
  const exportYaml = () =>
    downloadText(exportFilename(workflow), toYaml(exportShape(workflow)), "application/x-yaml");
  const items: MenuItem[] = [
    {
      label: t("open"),
      icon: <FolderOpen {...ICON} />,
      onSelect: () => router.push(`/workflows/${String(workflow.id)}`),
    },
    {
      label: t("run"),
      icon: <Play {...ICON} />,
      onSelect: () => m.launch.mutate("apply"),
      disabled: busy,
    },
    {
      label: t("plan"),
      icon: <FileSearch {...ICON} />,
      onSelect: () => m.launch.mutate("plan"),
      disabled: busy,
    },
    {
      label: t("duplicate"),
      icon: <Copy {...ICON} />,
      onSelect: () => m.duplicate.mutate(),
      disabled: m.duplicate.isPending,
    },
    { label: t("export"), icon: <Download {...ICON} />, onSelect: exportYaml },
    {
      label: t("destroy"),
      icon: <Undo2 {...ICON} />,
      onSelect: () => ask("destroy"),
      danger: true,
      separated: true,
    },
    { label: t("delete"), icon: <Trash2 {...ICON} />, onSelect: () => ask("delete"), danger: true },
  ];
  return items;
}

/** Open, run, plan, duplicate, export, destroy and delete; destructive ones are confirmed. */
export function WorkflowMenu({ workflow }: { workflow: WorkflowDef }) {
  const t = useTranslations("workflows");
  const tl = useTranslations("workflowList");
  const common = useTranslations("common");
  const [danger, setDanger] = useState<Danger>(null);
  const mutations = useWorkflowMutations(workflow, () => setDanger(null));
  const destroying = danger === "destroy";
  return (
    <>
      <OverflowMenu
        items={useMenuItems(workflow, setDanger, mutations)}
        label={tl("actions", { name: workflow.name })}
      />
      <ConfirmDialog
        cancelLabel={common("cancel")}
        confirmLabel={destroying ? t("destroy") : common("delete")}
        onCancel={() => setDanger(null)}
        onConfirm={() =>
          destroying ? mutations.launch.mutate("destroy") : mutations.remove.mutate()
        }
        open={danger !== null}
        pending={mutations.launch.isPending || mutations.remove.isPending}
        title={destroying ? t("destroyTitle") : t("deleteTitle")}
      >
        {t(destroying ? "destroyText" : "deleteText", { name: workflow.name })}
      </ConfirmDialog>
      {mutations.error ? (
        <span className="w-full text-xs text-destructive" role="alert">
          {String(mutations.error)}
        </span>
      ) : null}
    </>
  );
}
