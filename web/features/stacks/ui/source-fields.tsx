"use client";

import { Combobox, type ComboboxOption } from "@sld/ui/combobox";
import { useTranslations } from "@/lib/i18n-client";
import { ENGINES } from "../lib/engines";
import type { FormSource } from "../lib/use-form-source";
import type { StackForm } from "../lib/stack-payload";
import { EngineLogo } from "./engine-logo";
import { Field } from "./field";

type Props = { form: StackForm; source: FormSource; error?: string };

/** "Reading the repository…" while a query runs; the field stays free text. */
function Status({ loading, failed }: { loading: boolean; failed: boolean }) {
  const t = useTranslations("stacks.source");
  if (!loading && !failed) return null;
  return <p className="text-xs text-muted-foreground" role="status">{loading ? t("reading") : t("unreadable")}</p>;
}

function SourceCombobox({ name, value, options, onChange, error }: {
  name: "branch" | "project_path" | "tf_version";
  value: string;
  options: ComboboxOption[];
  onChange: (value: string) => void;
  error?: string;
}) {
  const id = `s-${name}`;
  return (
    <Combobox
      describedBy={error ? `${id}-error` : undefined}
      id={id}
      invalid={Boolean(error)}
      onChange={onChange}
      options={options}
      value={value}
    />
  );
}

/** Branches (default first) and tags of the repository. */
export function BranchField({ form, source, error, set }: Props & { set: (value: string) => void }) {
  const t = useTranslations("stacks.source");
  const label = useTranslations("stacks.fields");
  const { refs } = source.queries;
  const data = refs.data;
  const options: ComboboxOption[] = [
    ...(data?.branches ?? []).map((b) => ({ value: b, group: t("branches"), hint: b === data?.default ? t("default") : undefined })),
    ...(data?.tags ?? []).map((tag) => ({ value: tag, group: t("tags") })),
  ];
  return (
    <Field error={error} id="s-branch" label={label("branch")}>
      <SourceCombobox error={error} name="branch" onChange={set} options={options} value={form.branch} />
      <Status failed={refs.isError} loading={refs.isFetching} />
    </Field>
  );
}

/** Folders holding IaC at the chosen ref, each with the engine it was detected as. */
export function PathField({ form, source, error }: Props) {
  const t = useTranslations("stacks.source");
  const label = useTranslations("stacks.fields");
  const { stacks } = source.queries;
  const options: ComboboxOption[] = (stacks.data?.stacks ?? []).map((s) => ({
    value: s.path,
    label: s.path || t("root"),
    icon: <EngineLogo iacType={s.iac_type} />,
    hint: ENGINES[s.iac_type as keyof typeof ENGINES]?.name ?? s.iac_type,
  }));
  return (
    <Field error={error} id="s-project_path" label={label("project_path")}>
      <SourceCombobox error={error} name="project_path" onChange={source.onPath} options={options} value={form.project_path} />
      <Status failed={stacks.isError} loading={stacks.isFetching} />
      {stacks.data && !options.length ? <p className="text-xs text-muted-foreground">{t("noStacks")}</p> : null}
    </Field>
  );
}

/** Releases of the engine; the repo's pin (or the newest) marked. */
export function VersionField({ form, source, error, set }: Props & { set: (value: string) => void }) {
  const t = useTranslations("stacks.source");
  const label = useTranslations("stacks.fields");
  const { versions } = source.queries;
  const data = versions.data;
  const pinned = source.current?.iac_type === form.iac_type && Boolean(source.current.version);
  const options: ComboboxOption[] = (data?.versions ?? []).map((v) => ({
    value: v,
    hint: v === data?.default ? (pinned ? t("pinned") : t("latest")) : undefined,
  }));
  return (
    <Field error={error} id="s-tf_version" label={label("tf_version")}>
      <SourceCombobox error={error} name="tf_version" onChange={set} options={options} value={form.tf_version} />
    </Field>
  );
}
