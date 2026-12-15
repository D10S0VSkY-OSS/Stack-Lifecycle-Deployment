"use client";

import { useTranslations } from "@/lib/i18n-client";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button, Card, Input, Label, Select } from "@sld/ui";
import type { SldUser } from "@/lib/sld";
import { splitList } from "../lib/forms";
import { platformApi } from "../lib/platform-api";
import { useRoleCopy } from "../lib/role-copy";
import { useRoles } from "../lib/use-roles";

/** Role options from the API, so custom roles can be assigned too. */
function RoleOptions() {
  const { data } = useRoles();
  const copy = useRoleCopy();
  return (data ?? [])
    .filter((r) => r.key !== "pending")
    .map((r) => <option key={r.key} value={r.key}>{copy(r).label}</option>);
}

export function CreateUserCard() {
  const tp = useTranslations("projectTerm");
  const col = useTranslations("columns");
  const common = useTranslations("common");
  const copy = useTranslations("screens.forms");
  const qc = useQueryClient();
  const [username, setUsername] = useState("");
  const [fullname, setFullname] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [squad, setSquad] = useState("");
  const [role, setRole] = useState("developer");
  const create = useMutation({
    mutationFn: () =>
      platformApi.createUser({ username, fullname, email, password, squad: splitList(squad), role: [role] }),
    onSuccess: () => {
      setUsername("");
      setFullname("");
      setEmail("");
      setPassword("");
      void qc.invalidateQueries({ queryKey: ["users"] });
    },
  });

  return (
    <Card className="flex flex-col gap-3 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">
        {copy("newUser")}
      </h2>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="u-user">{copy("username")}</Label>
          <Input id="u-user" onChange={(e) => setUsername(e.target.value)} value={username} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="u-full">{copy("fullname")}</Label>
          <Input id="u-full" onChange={(e) => setFullname(e.target.value)} value={fullname} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="u-mail">{col("email")}</Label>
          <Input id="u-mail" onChange={(e) => setEmail(e.target.value)} type="email" value={email} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="u-pass">{copy("initialPassword")}</Label>
          <Input
            autoComplete="new-password"
            id="u-pass"
            onChange={(e) => setPassword(e.target.value)}
            type="password"
            value={password}
          />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="u-squad">{tp("labelPlural")}</Label>
          <Input id="u-squad" onChange={(e) => setSquad(e.target.value)} placeholder={copy("squadsExample")} value={squad} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="u-role">{col("role")}</Label>
          <Select
            id="u-role"
            onChange={(e) => setRole(e.target.value)}
            value={role}
          >
            <RoleOptions />
          </Select>
        </div>
      </div>
      <div>
        <Button
          disabled={!username || !fullname || !email || !password || create.isPending}
          onClick={() => create.mutate()}
        >
          {create.isPending ? copy("creating") : copy("createUser")}
        </Button>
      </div>
      {create.isError ? (
        <p className="text-sm text-destructive">{String(create.error)}</p>
      ) : null}
    </Card>
  );
}

export function EditUserCard({ user, onClose }: { user: SldUser; onClose: () => void }) {
  const tp = useTranslations("projectTerm");
  const col = useTranslations("columns");
  const common = useTranslations("common");
  const copy = useTranslations("screens.forms");
  const qc = useQueryClient();
  const [fullname, setFullname] = useState(user.fullname ?? "");
  const [email, setEmail] = useState(user.email ?? "");
  const [squad, setSquad] = useState(user.squad.join(", "));
  const [role, setRole] = useState(user.role[0] ?? "developer");
  const [active, setActive] = useState(user.is_active);
  const [password, setPassword] = useState("");
  const patch = useMutation({
    mutationFn: async () => {
      await platformApi.updateUser(user.id, {
        fullname,
        ...(email ? { email } : {}),
        is_active: active,
        squad: splitList(squad),
        role: [role],
      });
      // Empty keeps the current password; a new one has its own call.
      if (password) await platformApi.setPassword(user.id, password);
    },
    onSuccess: () => {
      onClose();
      void qc.invalidateQueries({ queryKey: ["users"] });
    },
  });
  return (
    <Card className="flex flex-col gap-3 border-primary/40 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">
        {copy("editUser", { username: user.username })}
      </h2>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="eu-full">{copy("fullname")}</Label>
          <Input id="eu-full" onChange={(e) => setFullname(e.target.value)} value={fullname} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="eu-mail">{col("email")}</Label>
          <Input id="eu-mail" onChange={(e) => setEmail(e.target.value)} type="email" value={email} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="eu-squad">{tp("labelPlural")}</Label>
          <Input id="eu-squad" onChange={(e) => setSquad(e.target.value)} value={squad} />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="eu-role">{col("role")}</Label>
          <Select
            id="eu-role"
            onChange={(e) => setRole(e.target.value)}
            value={role}
          >
            <RoleOptions />
          </Select>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="eu-pass">{copy("newPassword")}</Label>
          <Input
            autoComplete="new-password"
            id="eu-pass"
            onChange={(e) => setPassword(e.target.value)}
            type="password"
            value={password}
          />
        </div>
        <label className="flex items-end gap-2 pb-2 text-sm">
          <input
            checked={active}
            onChange={(e) => setActive(e.target.checked)}
            type="checkbox"
          />
          <span>{col("active")}</span>
        </label>
      </div>
      <div className="flex items-center gap-3">
        <Button disabled={patch.isPending} onClick={() => patch.mutate()}>
          {patch.isPending ? common("saving") : common("save")}
        </Button>
        <Button onClick={onClose} variant="ghost">
          {common("cancel")}
        </Button>
      </div>
      {patch.isError ? (
        <p className="text-sm text-destructive">{String(patch.error)}</p>
      ) : null}
    </Card>
  );
}
