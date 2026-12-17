"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { Button, Input, Select } from "@sld/ui";
import { Dialog } from "@sld/ui/dialog";
import { useProjects } from "@/features/onboarding/lib/api";
import { Field } from "@/features/stacks/ui/field";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { SldError } from "@/lib/sld";
import { APP_NAME, type AppId } from "../lib/apps";
import { useNewApp } from "../lib/use-catalogue";
import styles from "./blueprints.module.css";

function AppForm({ id }: { id: AppId }) {
  const t = useTranslations("blueprints.newApp");
  const can = usePermissions();
  const projects = useProjects(useWorkspaces().current?.slug).data ?? [];
  const { create, creating, error } = useNewApp();
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim();
    const project = text("project");
    create({ template: id, name: text("name"), owner: text("owner"), projects: project ? [project] : [] });
  };
  return (
    <form className="flex flex-col gap-4" onSubmit={submit}>
      <Field help={t("nameHelp")} id="app-name" label={t("name")}>
        <Input aria-describedby="app-name-help" autoComplete="off" id="app-name" maxLength={49} name="name" pattern={APP_NAME} required title={t("nameHelp")} />
      </Field>
      <Field help={t("ownerHelp")} id="app-owner" label={t("owner")}>
        <Input aria-describedby="app-owner-help" autoComplete="off" id="app-owner" maxLength={39} name="owner" pattern="[A-Za-z0-9\-]*" />
      </Field>
      <Field id="app-project" label={t("project")}>
        <Select id="app-project" name="project">
          {can({ permission: "stacks:write" }) ? <option value="">{t("everyProject")}</option> : null}
          {projects.map((p) => <option key={p.id} value={p.slug}>{p.name}</option>)}
        </Select>
      </Field>
      <p className="m-0 text-sm text-muted-foreground">
        {t("token")} <Link href="/integrations">{t("integrations")}</Link>
      </p>
      {error ? <p className={styles.error} role="alert">{error instanceof SldError && error.code === "GITHUB_NOT_CONNECTED" ? t("notConnected") : error.message}</p> : null}
      <Button aria-busy={creating} disabled={creating} type="submit">{creating ? t("creating") : t("create")}</Button>
    </form>
  );
}

/** The button that creates an application, and its short form. */
export function AppActions({ id }: { id: AppId }) {
  const t = useTranslations("blueprints.newApp");
  const common = useTranslations("common");
  const [open, setOpen] = useState(false);
  return (
    <div className={styles.actions}>
      <button aria-haspopup="dialog" className={`sld-btn ${styles.pill} ${styles.primary}`} onClick={() => setOpen(true)} type="button">
        {t("create")}
      </button>
      <Dialog closeLabel={common("close")} onClose={() => setOpen(false)} open={open} title={t("title")}>
        <AppForm id={id} />
      </Dialog>
    </div>
  );
}
