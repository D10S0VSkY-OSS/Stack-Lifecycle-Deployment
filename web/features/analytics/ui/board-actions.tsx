"use client";

import { Button } from "@sld/ui";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { Copy, Pencil, Plus, Trash2 } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import { useDeployments } from "@/features/deployments/lib/use-deployments";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useTranslations } from "@/lib/i18n-client";
import { useDashboardsApi } from "./use-dashboards-api";
import type { Dashboard } from "../contracts";
import { useBoardName } from "./dashboard-tabs";
import { NameDialog } from "./name-dialog";
import styles from "./dashboard.module.css";
import { useBoardChange } from "./use-dashboards";

type Open = "create" | "rename" | "duplicate" | "delete" | null;
type Named = { name: string; squad?: string };
type Change = {
  isPending: boolean;
  error: Error | null;
  reset: () => void;
  mutate: (v: Named) => void;
};

/** The four commands; each closes its dialog and moves to the right dashboard. */
function useBoardCommands(board: Dashboard | undefined, close: () => void) {
  const router = useRouter();
  const pathname = usePathname();
  const go = (id?: string) => (close(), router.replace(id ? `${pathname}?board=${id}` : pathname));
  const id = board?.id ?? "";
  const { createDashboard, deleteDashboard, duplicateDashboard, renameDashboard } = useDashboardsApi();
  return {
    create: useBoardChange(
      ({ name, squad }: Named) => createDashboard(name, squad),
      (b) => go(b.id),
    ),
    rename: useBoardChange(
      ({ name }: Named) => renameDashboard(id, name),
      () => close(),
    ),
    duplicate: useBoardChange(
      ({ name }: Named) => duplicateDashboard(board!, name),
      (b) => go(b.id),
    ),
    remove: useBoardChange(
      () => deleteDashboard(id),
      () => go(),
    ),
  };
}

/** Squads seen in the person's deployments: where a new board can live. */
function useSquads() {
  const deploys = useDeployments();
  return [...new Set((deploys.data ?? []).map((d) => d.squad).filter(Boolean))].sort();
}

type Command = Exclude<Open, null>;
const owned = (board?: Dashboard) => !!board?.editable && board.kind !== "insight";

/** Each command's button: its icon and when it shows (insights: only new and duplicate). */
const COMMANDS: [Command, typeof Plus, (board?: Dashboard) => boolean][] = [
  ["create", Plus, () => true],
  ["rename", Pencil, owned],
  ["duplicate", Copy, (board) => !!board],
  ["delete", Trash2, owned],
];

type DialogsProps = { board?: Dashboard; open: Open; close: () => void };

/** The name dialogs and the delete confirmation behind the buttons. */
function BoardDialogs({ board, open, close }: DialogsProps) {
  const t = useTranslations("analytics.boards");
  const common = useTranslations("common");
  const cmd = useBoardCommands(board, close);
  const squads = useSquads();
  const nameOf = useBoardName();
  const name = board ? nameOf(board) : "";
  const dialog = (key: Command, change: Change) => ({
    open: open === key,
    pending: change.isPending,
    error: change.error,
    onClose: () => (change.reset(), close()),
    onSubmit: (value: string, squad?: string) => change.mutate({ name: value, squad }),
  });
  return (
    <>
      <NameDialog
        {...dialog("create", cmd.create)}
        title={t("new")}
        confirm={t("create")}
        squads={squads}
      />
      <NameDialog
        {...dialog("rename", cmd.rename)}
        title={t("rename")}
        confirm={common("save")}
        initial={name}
      />
      <NameDialog
        {...dialog("duplicate", cmd.duplicate)}
        title={t("duplicate")}
        confirm={t("duplicate")}
        initial={t("copyOf", { name })}
      />
      <ConfirmDialog
        open={open === "delete"}
        title={t("delete")}
        confirmLabel={t("delete")}
        cancelLabel={common("cancel")}
        pending={cmd.remove.isPending}
        onConfirm={() => cmd.remove.mutate(undefined)}
        onCancel={close}
      >
        <p>{t("deleteText", { name })}</p>
        <p>{common("irreversible")}</p>
      </ConfirmDialog>
    </>
  );
}

/** New, rename, duplicate and delete for the dashboard on screen. */
export function BoardActions({ board }: { board?: Dashboard }) {
  const t = useTranslations("analytics.boards");
  const [open, setOpen] = useState<Open>(null);
  // Every command writes a board: none shows without dashboards:write (the API decides).
  if (!usePermissions()({ permission: "dashboards:write" })) return null;
  return (
    <div className={styles.actions}>
      {COMMANDS.filter(([, , shows]) => shows(board)).map(([key, Icon]) => (
        <Button key={key} size="sm" variant="ghost" onClick={() => setOpen(key)}>
          <Icon aria-hidden size={15} />
          {t(key === "create" ? "new" : key)}
        </Button>
      ))}
      <BoardDialogs board={board} open={open} close={() => setOpen(null)} />
    </div>
  );
}
