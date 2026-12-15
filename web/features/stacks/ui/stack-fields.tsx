"use client";

import type { ReactNode } from "react";
import { Input, Label, Switch } from "@sld/ui";
import { Listbox } from "@sld/ui/listbox";
import { TagInput } from "@sld/ui/collection-inputs";
import { useProjects } from "@/features/onboarding/lib/api";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { IAC_TYPES } from "../lib/engine-options";
import { ENGINES } from "../lib/engines";
import type { StackForm } from "../lib/stack-payload";
import { EngineLogo } from "./engine-logo";
import { Field } from "./field";
import { IconPicker } from "./icon-picker";
import { EngineOptionFields } from "./engine-option-fields";
import type { FormSource } from "../lib/use-form-source";
import { BranchField, PathField, VersionField } from "./source-fields";

export type SetField = <K extends keyof StackForm>(key: K, value: StackForm[K]) => void;
export interface SectionProps {
  form: StackForm;
  set: SetField;
  /** Message of the field that failed the last check. */
  errorFor: (key: keyof StackForm) => string | undefined;
}

type TextKey = "stack_name" | "git_repo" | "description";
const PLACEHOLDERS: Partial<Record<TextKey, string>> = {
  stack_name: "aws_mi_stack",
  git_repo: "https://… o http://git-http:8300/stacks.git",
};

const list = (text: string) => text.split(",").map((s) => s.trim()).filter(Boolean);

function TextField({ name, form, set, errorFor, wide, onChange, onCommit }: SectionProps & {
  name: TextKey;
  wide?: boolean;
  /** Instead of setting the field. */
  onChange?: (value: string) => void;
  /** The value is final: on blur or Enter. */
  onCommit?: () => void;
}) {
  const t = useTranslations("stacks.fields");
  const helpText = useTranslations("stacks.fieldHelp");
  const id = `s-${name}`;
  const error = errorFor(name);
  const help = name === "stack_name" ? helpText("stack_name") : undefined;
  const describedBy = [help && `${id}-help`, error && `${id}-error`].filter(Boolean).join(" ");
  return (
    <Field error={error} help={help} id={id} label={t(name)} wide={wide}>
      <Input
        aria-describedby={describedBy || undefined}
        aria-invalid={Boolean(error)}
        id={id}
        onBlur={onCommit}
        onChange={(e) => (onChange ? onChange(e.target.value) : set(name, e.target.value))}
        onKeyDown={(e) => e.key === "Enter" && onCommit?.()}
        placeholder={PLACEHOLDERS[name]}
        value={form[name]}
      />
    </Field>
  );
}

/** A fieldset with its legend; the form is a column of these. */
export function FormSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <fieldset className="m-0 flex min-w-0 flex-col gap-3 border-0 border-t border-solid border-border p-0 pt-4 first:border-t-0 first:pt-0">
      <legend className="mb-2 text-sm font-semibold text-foreground">{title}</legend>
      <div className="grid gap-3 sm:grid-cols-2">{children}</div>
    </fieldset>
  );
}

/** Name, repo, and the branch and folder the repo offers. */
export function RepoFields(props: SectionProps & { source: FormSource }) {
  const { form, set, errorFor, source } = props;
  return (
    <>
      <TextField {...props} name="stack_name" />
      <TextField {...props} name="git_repo" onChange={source.onRepo} onCommit={source.commitRepo} />
      <BranchField error={errorFor("branch")} form={form} set={(v) => set("branch", v)} source={source} />
      <PathField error={errorFor("project_path")} form={form} source={source} />
    </>
  );
}

const ENGINE_OPTIONS = IAC_TYPES.map((type) => ({
  value: type,
  label: ENGINES[type].name,
  icon: <EngineLogo iacType={type} />,
}));

/** Engine picker and its typed options; switching engine clears options of the old one. */
export function EngineFields(props: SectionProps & { source: FormSource }) {
  const t = useTranslations("stacks.fields");
  const { form, set, errorFor, source } = props;
  return (
    <>
      <Field id="s-iac" label={t("iac_type")}>
        <Listbox id="s-iac" onChange={source.onEngine} options={ENGINE_OPTIONS} value={form.iac_type} />
      </Field>
      <VersionField error={errorFor("tf_version")} form={form} set={(v) => set("tf_version", v)} source={source} />
      <EngineOptionFields
        iacType={form.iac_type}
        json={form.engine_options}
        onChange={(json) => set("engine_options", json)}
        suggestions={source.suggestions}
      />
      {errorFor("engine_options") ? (
        <p className="text-xs text-destructive sm:col-span-2" role="alert">{errorFor("engine_options")}</p>
      ) : null}
    </>
  );
}

export function AccessFields({ form, set }: SectionProps) {
  const t = useTranslations("stacks.fields");
  const input = useTranslations("stackForm.input");
  const help = useTranslations("stacks.fieldHelp");
  const projects = useProjects(useWorkspaces().current?.slug).data ?? [];
  const suggestions = ["*", ...projects.map((p) => p.slug)];
  return (
    <>
      <Field help={help("squad_access")} id="s-squad_access" label={t("squad_access")} wide>
        <TagInput
          id="s-squad_access"
          onChange={(squads) => set("squad_access", squads.join(", "))}
          placeholder={input("addTag")}
          removeLabel={input("removeTag", { tag: "{tag}" })}
          suggestions={suggestions}
          value={list(form.squad_access)}
        />
      </Field>
      <div className="flex items-center gap-2 sm:col-span-2">
        <Switch checked={form.requires_admin_approval} id="s-approval" onCheckedChange={(v) => set("requires_admin_approval", v)} />
        <Label htmlFor="s-approval">{t("requires_admin_approval")}</Label>
      </div>
    </>
  );
}

export function AboutFields(props: SectionProps) {
  const t = useTranslations("stacks.fields");
  const input = useTranslations("stackForm.input");
  return (
    <>
      <TextField {...props} name="description" wide />
      <IconPicker
        iacType={props.form.iac_type}
        imagePath={props.form.icon_path}
        onChange={(icon) => { props.set("icon", icon); props.set("icon_path", ""); }}
        onPickImage={(path) => { props.set("icon", ""); props.set("icon_path", path); }}
        stackName={props.form.stack_name}
        value={props.form.icon}
      />
      <Field id="s-tags" label={t("tags")} wide>
        <TagInput
          id="s-tags"
          onChange={(tags) => props.set("tags", tags.join(", "))}
          placeholder={input("addTag")}
          removeLabel={input("removeTag", { tag: "{tag}" })}
          value={list(props.form.tags)}
        />
      </Field>
    </>
  );
}
