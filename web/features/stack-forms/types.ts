/** Deploy form of a stack, as `GET /stacks/{id}/form` returns it. */
export type Kind = "string" | "number" | "bool" | "list" | "map" | "object" | "object_list" | "any";

export type Widget =
  | "text" | "select" | "password" | "textarea" | "number" | "toggle" | "tags"
  | "multiselect" | "keyvalue" | "json" | "group" | "rows";

export type Scalar = string | number | boolean;

export interface FormField {
  kind: Kind;
  widget: Widget;
  label: string;
  help: string;
  options: string[];
  default: unknown;
  required: boolean;
  pattern: string | null;
  visible_when: { field: string; equals: Scalar | null } | null;
  /** Default per environment name, applied when the deploy targets it. */
  env_defaults: Record<string, unknown>;
  sensitive: boolean;
  subfields: { name: string; kind: Kind }[];
  /** `new` since the last save, `removed` from variables.tf. */
  status: "ok" | "new" | "removed";
}

export interface FormSection {
  id: string;
  title: string;
  fields: string[];
}

export interface StackFormSchema {
  version: number;
  customized: boolean;
  sections: FormSection[];
  fields: Record<string, FormField>;
}

export type FormValues = Record<string, unknown>;
