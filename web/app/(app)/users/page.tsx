"use client";

import { HubTabs } from "@/features/shell/ui/hub-tabs";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { Badge, Button, DataTable } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { ListSearch, useListSearch } from "@/features/shell/ui/list-search";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import type { SldUser } from "@/lib/sld";
import { exportCsv } from "@/lib/csv";
import { useTranslations } from "@/lib/i18n-client";
import { useRoleCopy } from "@/features/admin/lib/role-copy";
import { useRoles } from "@/features/admin/lib/use-roles";
import { CreateUserCard, EditUserCard } from "@/features/admin/ui/user-cards";
import { platformApi, toUser, type PlatformUser } from "@/features/admin/lib/platform-api";
import { ALL } from "@/features/workspaces/ui/project-picker";
import { useInfiniteList } from "@/lib/use-infinite-list";

const PENDING_KEY = ["users", "pending"] as const;

function UsersHeader() {
  const t = useTranslations("admin");
  const common = useTranslations("common");
  const s = useTranslations("screens.users");
  const pending = useQuery({ queryKey: PENDING_KEY, queryFn: platformApi.pendingUsers }).data?.length ?? 0;
  return (
    <div className="flex flex-wrap items-center gap-3">
      <h1 className="text-xl font-bold text-foreground">{s("title")}</h1>
      <div className="ml-auto flex flex-wrap gap-2">
        <Link className="sld-btn sld-btn-outline" href="/users/pending">
          {t("pending.link")} {pending ? `(${String(pending)})` : ""}
        </Link>
        <Link className="sld-btn sld-btn-outline" href="/account">{t("users.account")}</Link>
        <Button onClick={() => void platformApi.users().then((users) => exportCsv("users.csv", users))} variant="outline">
          {common("exportCsv")}
        </Button>
      </div>
    </div>
  );
}

type UserAction = { kind: "deactivate" | "delete"; user: SldUser };

const ACTIONS: Record<UserAction["kind"], (u: SldUser) => Promise<unknown>> = {
  deactivate: (u) => platformApi.deactivateUser(u.id),
  delete: (u) => platformApi.deleteUser(u.id),
};

/** Confirms deactivating or deleting an account; deleting is only offered once deactivated. */
function UserActionDialog({ action, onClose }: { action: UserAction | null; onClose: () => void }) {
  const t = useTranslations("admin.users");
  const common = useTranslations("common");
  const qc = useQueryClient();
  const run = useMutation({
    mutationFn: (a: UserAction) => ACTIONS[a.kind](a.user),
    onSuccess: () => {
      onClose();
      void qc.invalidateQueries({ queryKey: ["users"] });
    },
  });
  const kind = action?.kind ?? "deactivate";
  return (
    <ConfirmDialog
      cancelLabel={common("cancel")}
      confirmLabel={t(kind)}
      onCancel={() => { run.reset(); onClose(); }}
      onConfirm={() => action && run.mutate(action)}
      open={Boolean(action)}
      pending={run.isPending}
      title={t(`${kind}Title`, { username: action?.user.username })}
    >
      {t(`${kind}Body`)}
      {run.error ? <p className="pt-2 text-destructive" role="alert">{run.error.message}</p> : null}
    </ConfirmDialog>
  );
}

export default function UsersPage() {
  const tp = useTranslations("projectTerm");
  const list = useInfiniteList<PlatformUser, SldUser>(["users", "pages"], platformApi.usersPath, toUser);
  const { data: roles } = useRoles();
  const copy = useRoleCopy();
  const t = useTranslations("admin.users");
  const col = useTranslations("columns");
  const common = useTranslations("common");
  const s = useTranslations("screens.users");
  const roleLabel = (key: string) => copy(roles?.find((r) => r.key === key) ?? { key }).label;
  const [action, setAction] = useState<UserAction | null>(null);
  const [editing, setEditing] = useState<SldUser | null>(null);
  const search = useListSearch(list.items, (u) =>
    [u.username, u.fullname, u.email, ...u.squad, ...u.role.map(roleLabel)].join(" "),
  );

  if (list.isLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <BrandSpinner size={40} />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-4">
      <UsersHeader />
      <HubTabs active="users" hub="admin" />
      {editing ? (
        <EditUserCard key={editing.id} onClose={() => setEditing(null)} user={editing} />
      ) : (
        <CreateUserCard />
      )}
      <ListSearch {...search} />
      <DataTable<SldUser>
        columns={[
          { key: "id", header: col("id"), width: "48px" },
          { key: "username", header: col("user") },
          { key: "fullname", header: col("name") },
          { key: "email", header: col("email") },
          {
            key: "role",
            header: col("role"),
            render: (u) => (
              <span className="flex flex-wrap gap-1">
                {u.role.map((r) => (
                  <Badge key={r} variant={r === "pending" ? "destructive" : "secondary"}>
                    {roleLabel(r)}
                  </Badge>
                ))}
              </span>
            ),
          },
          {
            key: "squad",
            header: tp("labelPlural"),
            render: (u) => <span className="font-mono text-xs">{u.squad.map((slug) => (slug === ALL ? tp("picker.all") : slug)).join(", ") || "—"}</span>,
          },
          {
            key: "is_active",
            header: col("active"),
            render: (u) => <Badge variant={u.is_active ? "default" : "destructive"}>{u.is_active ? col("yes") : col("no")}</Badge>,
          },
          {
            key: "id",
            header: "",
            align: "right",
            render: (u) => (
              <span className="flex items-center justify-end gap-2">
                <Button onClick={() => setEditing(u)} size="sm" variant="outline">
                  {common("edit")}
                </Button>
                {u.is_active ? (
                  <Button onClick={() => setAction({ kind: "deactivate", user: u })} size="sm" variant="outline">
                    {t("deactivate")}
                  </Button>
                ) : (
                  <Button onClick={() => setAction({ kind: "delete", user: u })} size="sm" variant="destructive">
                    {t("delete")}
                  </Button>
                )}
              </span>
            ),
          },
        ]}
        data={search.shown}
        emptyLabel={s("empty")}
        getRowKey={(u) => u.id}
        hasMore={list.hasMore}
        onEndReached={list.loadMore}
        hoverable
      />
      <UserActionDialog action={action} onClose={() => setAction(null)} />
    </div>
  );
}
