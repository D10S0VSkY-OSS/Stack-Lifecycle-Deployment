"use client";

import { useState } from "react";
import { Button, Card, Input, Label, Select } from "@sld/ui";
import { useEnvironments, useProjects } from "@/features/onboarding/lib/api";
import { useTranslations } from "@/lib/i18n-client";
import { useWorkspaceRoles, useWorkspaceWrite } from "../lib/api";

type Created = { token: string };

/** Invite by email; the link carries a one-time token and is shown only here, once. */
export function InviteForm({ ws }: { ws: string }) {
  const t = useTranslations("members.invite");
  const roles = (useWorkspaceRoles(ws).data ?? []).filter((r) => !r.key.includes("."));
  const projects = useProjects(ws).data ?? [];
  const environments = useEnvironments(ws).data ?? [];
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("");
  const [project, setProject] = useState("");
  const [environment, setEnvironment] = useState("");
  // Only the chosen project's environments, or shared ones: the API checks it too.
  const envOptions = environments.filter((e) => !e.project_id || e.project_id === project);
  const [link, setLink] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const write = useWorkspaceWrite<Created>(ws);
  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    const body = { email, role, project: project || null, environment: environment || null };
    write.mutate(
      { method: "POST", path: "/invitations", body },
      {
        onSuccess: (created) => {
          setLink(`${window.location.origin}/invitations/${encodeURIComponent(created.token)}`);
          setEmail("");
        },
      },
    );
  };
  const copy = async () => (await navigator.clipboard.writeText(link ?? ""), setCopied(true));
  return (
    <Card className="flex flex-col gap-3 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">
        {t("title")}
      </h2>
      <form className="grid gap-3 sm:grid-cols-5 sm:items-end" onSubmit={submit}>
        <div className="flex flex-col gap-1.5 sm:col-span-2">
          <Label htmlFor="inv-email">{t("email")}</Label>
          <Input
            id="inv-email"
            onChange={(e) => setEmail(e.target.value)}
            required
            type="email"
            value={email}
          />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="inv-role">{t("role")}</Label>
          <Select id="inv-role" onChange={(e) => setRole(e.target.value)} required value={role}>
            <option value="">—</option>
            {roles.map((r) => (
              <option key={r.id} value={r.key}>
                {r.name}
              </option>
            ))}
          </Select>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="inv-project">{t("project")}</Label>
          <Select
            id="inv-project"
            onChange={(e) => (setProject(e.target.value), setEnvironment(""))}
            value={project}
          >
            <option value="">—</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </Select>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="inv-env">{t("environment")}</Label>
          <Select
            disabled={!project}
            id="inv-env"
            onChange={(e) => setEnvironment(e.target.value)}
            value={environment}
          >
            <option value="">—</option>
            {envOptions.map((e) => (
              <option key={e.id} value={e.id}>
                {e.name}
              </option>
            ))}
          </Select>
        </div>
        <Button
          className="sm:col-span-5 sm:justify-self-start"
          disabled={write.isPending}
          type="submit"
        >
          {t("send")}
        </Button>
      </form>
      <p className="text-xs text-muted-foreground">{t("envHint")}</p>
      {write.isError ? (
        <p className="text-sm text-destructive" role="alert">
          {write.error.message}
        </p>
      ) : null}
      {link ? (
        <div className="flex flex-col gap-2 rounded-lg border border-border p-3" role="status">
          <Label htmlFor="inv-link">{t("linkTitle")}</Label>
          <Input id="inv-link" readOnly value={link} onFocus={(e) => e.currentTarget.select()} />
          <p className="text-xs text-muted-foreground">{t("linkHint")}</p>
          <Button
            className="self-start"
            onClick={() => void copy()}
            type="button"
            variant="outline"
          >
            {copied ? t("copied") : t("copy")}
          </Button>
        </div>
      ) : null}
    </Card>
  );
}
