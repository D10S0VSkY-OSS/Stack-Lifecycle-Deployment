"use client";

import { useState } from "react";
import { X } from "lucide-react";
import { Badge, Button, DataTable, type Column } from "@sld/ui";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { Dialog } from "@sld/ui/dialog";
import { useEnvironments, useProjects } from "@/features/onboarding/lib/api";
import { useTranslations } from "@/lib/i18n-client";
import { ListSearch, useListSearch } from "@/features/shell/ui/list-search";
import {
  useMembers,
  useWorkspaceRoles,
  useWorkspaceWrite,
  type Binding,
  type Member,
} from "../lib/api";
import { BindingForm } from "./binding-form";
import { InviteForm } from "./invite-form";

/** Readable scope of a binding: "todo el workspace", or project · environment names. */
function useScope(ws: string) {
  const t = useTranslations("members.table");
  const projects = new Map((useProjects(ws).data ?? []).map((p) => [p.id, p.name]));
  const envs = new Map((useEnvironments(ws).data ?? []).map((e) => [e.id, e.name]));
  return (b: Binding) =>
    !b.project_id && !b.environment_id
      ? t("everywhere")
      : t("scope", {
          project: (b.project_id && projects.get(b.project_id)) || t("anyProject"),
          environment: (b.environment_id && envs.get(b.environment_id)) || t("anyEnvironment"),
        });
}

function Bindings({ ws, member }: { ws: string; member: Member }) {
  const t = useTranslations("members.table");
  const scope = useScope(ws);
  const roles = new Map((useWorkspaceRoles(ws).data ?? []).map((r) => [r.id, r.name]));
  const write = useWorkspaceWrite(ws);
  if (!member.bindings.length)
    return <span className="text-muted-foreground">{t("noAccess")}</span>;
  return (
    <ul className="flex flex-wrap gap-1.5">
      {member.bindings.map((b) => {
        const role = roles.get(b.role_id) ?? b.role_key;
        return (
          <li key={b.id}>
            <Badge className="gap-1" variant="secondary">
              {role} · {scope(b)}
              <button
                aria-label={t("removeBinding", { role, scope: scope(b) })}
                onClick={() =>
                  write.mutate({ method: "DELETE", path: `/members/${member.id}/bindings/${b.id}` })
                }
                type="button"
              >
                <X aria-hidden size={12} />
              </button>
            </Badge>
          </li>
        );
      })}
    </ul>
  );
}

/** Members of the workspace: their access per project/environment, invite, remove. */
export function MembersPanel({ ws }: { ws: string }) {
  const t = useTranslations("members.table");
  const tb = useTranslations("members.binding");
  const tc = useTranslations("common");
  const { items, hasMore, loadMore } = useMembers(ws);
  const search = useListSearch(items, (m) => `${m.username} ${m.email}`);
  const write = useWorkspaceWrite(ws);
  const [adding, setAdding] = useState<Member | null>(null);
  const [removing, setRemoving] = useState<Member | null>(null);
  const columns: Column<Member>[] = [
    {
      key: "person",
      header: t("person"),
      render: (m) => (
        <div className="flex flex-col">
          <span className="font-medium">
            {m.username} {m.is_owner ? <Badge variant="success">{t("owner")}</Badge> : null}
          </span>
          <span className="text-xs text-muted-foreground">{m.email}</span>
        </div>
      ),
    },
    { key: "access", header: t("access"), render: (m) => <Bindings member={m} ws={ws} /> },
    {
      key: "actions",
      header: t("actions"),
      align: "right",
      render: (m) => (
        <div className="flex justify-end gap-2">
          <Button onClick={() => setAdding(m)} size="sm" variant="outline">
            {t("addBinding")}
          </Button>
          <Button onClick={() => setRemoving(m)} size="sm" variant="ghost">
            {t("remove")}
          </Button>
        </div>
      ),
    },
  ];
  const remove = () =>
    removing &&
    write.mutate(
      { method: "DELETE", path: `/members/${removing.id}` },
      { onSuccess: () => setRemoving(null) },
    );
  return (
    <div className="flex flex-col gap-4">
      <InviteForm ws={ws} />
      <ListSearch {...search} />
      <DataTable columns={columns} data={search.shown} getRowKey={(m) => m.id} hasMore={hasMore} onEndReached={loadMore} />
      {write.isError ? (
        <p className="text-sm text-destructive" role="alert">
          {write.error.message}
        </p>
      ) : null}
      <Dialog
        closeLabel={tc("close")}
        onClose={() => setAdding(null)}
        open={adding !== null}
        title={tb("title", { name: adding?.username ?? "" })}
      >
        {adding ? <BindingForm member={adding} onDone={() => setAdding(null)} ws={ws} /> : null}
      </Dialog>
      <ConfirmDialog
        cancelLabel={tc("cancel")}
        confirmLabel={t("remove")}
        onCancel={() => setRemoving(null)}
        onConfirm={remove}
        open={removing !== null}
        pending={write.isPending}
        title={t("removeTitle", { name: removing?.username ?? "" })}
      >
        {t("removeBody")}
      </ConfirmDialog>
    </div>
  );
}
