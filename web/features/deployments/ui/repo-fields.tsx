"use client";

import { useEffect } from "react";
import { Input, Select } from "@sld/ui";
import { TagInput } from "@sld/ui/collection-inputs";
import { useStackRepo } from "@/features/stacks/lib/queries";
import { useTranslations } from "@/lib/i18n-client";
import { useDebounced } from "@/lib/use-debounced";
import { parseTags } from "../lib/deploy-form";
import { withCurrent } from "../lib/deploy-inference";
import { FormField } from "./form-field";

type Values = Record<string, string>;
type Choices = { options: string[]; loading: boolean; failed: boolean };
type FieldProps = {
  name: string;
  values: Values;
  errors: Values;
  onChange: (key: string, value: string) => void;
  prefix: string;
};

/** A dropdown of what the repo offers; free text when the repo cannot be read
 *  (git://, ssh, a private host without integration, GitHub's rate limit). */
function ChoiceField({ name, values, errors, onChange, prefix, choices, blank }: FieldProps & {
  choices: Choices;
  /** Label of an empty first option, when "none" is a valid pick. */
  blank?: string;
}) {
  const t = useTranslations("deploys");
  const id = `${prefix}-${name}`;
  const error = errors[name] ? t(`errors.${errors[name]}`) : undefined;
  const common = { "aria-describedby": error ? `${id}-error` : undefined, "aria-invalid": Boolean(error), id };
  const options = withCurrent(choices.options, values[name] ?? "");
  return (
    <FormField error={error} id={id} label={t(`fields.${name}`)}>
      {choices.failed ? (
        <Input {...common} onChange={(e) => onChange(name, e.target.value)} value={values[name] ?? ""} />
      ) : (
        <Select {...common} disabled={choices.loading} onChange={(e) => onChange(name, e.target.value)} value={values[name] ?? ""}>
          {blank !== undefined ? <option value="">{blank}</option> : null}
          {options.map((option) => <option key={option} value={option}>{option}</option>)}
        </Select>
      )}
    </FormField>
  );
}

type Query = { isLoading: boolean; isError: boolean };
const choicesOf = (query: Query, options: string[] | undefined, enabled: boolean): Choices => ({
  options: options ?? [],
  loading: query.isLoading,
  failed: !enabled || query.isError,
});

/** Branch, path, tfvars file, engine version and tags, offered from the stack's repo. */
export function RepoFields(props: Omit<FieldProps, "name"> & { stackId: number | undefined; tagSuggestions: string[] }) {
  const t = useTranslations("deploys");
  const input = useTranslations("stackForm.input");
  const { values, onChange, prefix, stackId } = props;
  const path = useDebounced(values.project_path ?? "");
  const repo = useStackRepo(stackId, values.stack_branch ?? "", path);
  const on = stackId !== undefined;
  const versionDefault = repo.versions.data?.default ?? "";
  const defaultBranch = repo.branches.data?.default;
  useEffect(() => {
    if (defaultBranch && !values.stack_branch) onChange("stack_branch", defaultBranch);
  }, [defaultBranch, values.stack_branch, onChange]);
  const versions = choicesOf(repo.versions, repo.versions.data?.versions, on);
  return (
    <>
      <ChoiceField {...props} choices={choicesOf(repo.branches, repo.branches.data?.branches, on)} name="stack_branch" />
      <FormField id={`${prefix}-project_path`} label={t("fields.project_path")}>
        <Input id={`${prefix}-project_path`} onChange={(e) => onChange("project_path", e.target.value)} value={values.project_path ?? ""} />
      </FormField>
      <ChoiceField {...props} blank={t("fields.noTfvars")} choices={choicesOf(repo.tfvars, repo.tfvars.data?.files, on)} name="tfvar_file" />
      <ChoiceField
        {...props}
        blank={versionDefault ? t("fields.stackVersion", { version: versionDefault }) : undefined}
        choices={{ ...versions, options: versions.options.filter((v) => v !== versionDefault) }}
        name="tf_version"
      />
      <FormField className="sm:col-span-2" id={`${prefix}-tags`} label={t("fields.tags")}>
        <TagInput
          id={`${prefix}-tags`}
          onChange={(tags) => onChange("tags", tags.join(", "))}
          placeholder={input("addTag")}
          removeLabel={input("removeTag", { tag: "{tag}" })}
          suggestions={props.tagSuggestions}
          value={parseTags(values.tags ?? "")}
        />
      </FormField>
    </>
  );
}
