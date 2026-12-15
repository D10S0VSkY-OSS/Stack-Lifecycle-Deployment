import type { IacType } from "./engine-options";

/** How an engine option is edited; values follow `sld-worker/CONTRACT.md`. */
export type OptionKind = "text" | "toggle" | "tristate" | "choice" | "list" | "map" | "json";

export interface EngineOption {
  key: string;
  kind: OptionKind;
  choices?: readonly string[];
}

const CAPABILITIES = ["CAPABILITY_IAM", "CAPABILITY_NAMED_IAM", "CAPABILITY_AUTO_EXPAND"] as const;

/** Typed fields per engine; the zod schemas in engine-options.ts still validate the result. */
export const ENGINE_FIELDS: Record<IacType, readonly EngineOption[]> = {
  terraform: [],
  tofu: [],
  terragrunt: [
    { key: "tf_binary", kind: "choice", choices: ["terraform", "tofu"] },
    { key: "tf_version", kind: "text" },
    { key: "tf_args", kind: "list" },
    { key: "sld_backend", kind: "tristate" },
    { key: "flags", kind: "json" },
  ],
  pulumi: [
    { key: "backend_url", kind: "text" },
    { key: "stack", kind: "text" },
    { key: "secrets_provider", kind: "text" },
    { key: "refresh", kind: "toggle" },
  ],
  cloudformation: [
    { key: "template_file", kind: "text" },
    { key: "stack_name", kind: "text" },
    { key: "capabilities", kind: "list", choices: CAPABILITIES },
    { key: "role_arn", kind: "text" },
    { key: "tags", kind: "map" },
  ],
  cdk: [
    { key: "stacks", kind: "list" },
    { key: "toolkit_stack_name", kind: "text" },
    { key: "exclusively", kind: "toggle" },
  ],
  ansible: [
    { key: "playbook", kind: "text" },
    { key: "inventory", kind: "text" },
    { key: "limit", kind: "text" },
    { key: "tags", kind: "list" },
  ],
  helm: [
    { key: "chart", kind: "text" },
    { key: "repository", kind: "text" },
    { key: "version", kind: "text" },
    { key: "release", kind: "text" },
    { key: "namespace", kind: "text" },
    { key: "values_files", kind: "list" },
    { key: "create_namespace", kind: "toggle" },
  ],
  kustomize: [{ key: "path", kind: "text" }],
};

export const engineFields = (iacType: string): readonly EngineOption[] =>
  ENGINE_FIELDS[iacType as IacType] ?? [];

const isEmpty = (value: unknown) =>
  value === undefined ||
  value === "" ||
  (Array.isArray(value) && value.length === 0) ||
  (typeof value === "object" && value !== null && Object.keys(value).length === 0);

/** The options object behind the JSON text; invalid JSON reads as empty. */
export function readOptions(json: string): Record<string, unknown> {
  try {
    const value: unknown = JSON.parse(json.trim() || "{}");
    return value && typeof value === "object" && !Array.isArray(value) ? (value as Record<string, unknown>) : {};
  } catch {
    return {};
  }
}

/** Sets one option in the JSON text; an empty value removes the key so the worker default applies. */
export function writeOption(json: string, key: string, value: unknown): string {
  const options = { ...readOptions(json) };
  if (isEmpty(value)) delete options[key];
  else options[key] = value;
  return JSON.stringify(options, null, 2);
}
