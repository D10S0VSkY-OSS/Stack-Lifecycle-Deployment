import { parse as parseYaml } from "yaml";

export const VARIABLES_FILE_TYPES = ".tfvars,.hcl,.json,.yaml,.yml";

type Values = Record<string, unknown>;

const isObject = (value: unknown): value is Values =>
  typeof value === "object" && value !== null && !Array.isArray(value);

/** CloudFormation parameters: [{ ParameterKey, ParameterValue }]. */
const fromParameterList = (list: unknown[]): Values | null =>
  list.every((item) => isObject(item) && typeof item.ParameterKey === "string")
    ? Object.fromEntries(list.map((item) => [(item as Values).ParameterKey, (item as Values).ParameterValue]))
    : null;

/** Pulumi stack config: config: { "project:key": value } → { key: value }. */
const fromPulumiConfig = (config: Values): Values =>
  Object.fromEntries(Object.entries(config).map(([key, value]) => [key.split(":").pop()!, value]));

/** A tfvars value in JSON terms: quoted keys in maps, no trailing commas. */
const hclToJson = (value: string) =>
  value
    .replace(/^\s*#.*$|\s\/\/.*$/gm, "")
    .replace(/([{,\n]\s*)([A-Za-z_][\w-]*)\s*=/g, '$1"$2":')
    .replace(/"\s*\n\s*"/g, '",\n"')
    .replace(/([\]}"\d]|true|false)\s*\n(\s*")/g, "$1,\n$2")
    .replace(/,(\s*[\]}])/g, "$1");

const depth = (text: string) => (text.match(/[[{]/g)?.length ?? 0) - (text.match(/[\]}]/g)?.length ?? 0);

/** shortcut: key = value lines, lists and maps; no heredocs or expressions — tfvars rarely use them. */
function parseTfvars(text: string): Values {
  const out: Values = {};
  const lines = text.split("\n");
  for (let i = 0; i < lines.length; i++) {
    const match = /^\s*([A-Za-z_][\w-]*)\s*=\s*(.*)$/.exec(lines[i]);
    if (!match) continue;
    let value = match[2];
    while (depth(value) > 0 && i + 1 < lines.length) value += `\n${lines[++i]}`;
    out[match[1]] = JSON.parse(hclToJson(value.replace(/\s+#.*$/, "").trim()));
  }
  return out;
}

/** Variables from an uploaded file: tfvars, JSON (tfvars.json, CloudFormation
 *  parameters) or YAML (Helm values, Ansible extra vars, Pulumi config). */
export function parseVariablesFile(name: string, text: string): Values {
  const data: unknown = /\.(tfvars|hcl)$/i.test(name)
    ? parseTfvars(text)
    : /\.json$/i.test(name) ? JSON.parse(text) : parseYaml(text);
  if (Array.isArray(data)) {
    const params = fromParameterList(data);
    if (params) return params;
  }
  if (!isObject(data)) throw new Error("not a map of variables");
  return isObject(data.config) && Object.keys(data).every((key) => key === "config" || key === "encryptionsalt")
    ? fromPulumiConfig(data.config)
    : data;
}
