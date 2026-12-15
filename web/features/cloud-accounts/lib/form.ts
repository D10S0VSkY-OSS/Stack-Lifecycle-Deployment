import type { Account, AccountCreate, ProviderCard } from "./api";
import { toBindings, type Row } from "./bindings";

export type FormValues = {
  name: string;
  mode: AccountCreate["mode"];
  region: string;
  settings: Record<string, string | boolean>;
  credentials: Record<string, string>;
  variables: string;
  rows: Row[];
};

/** "KEY=value" lines of a custom account; blank lines are ignored. */
export function parseVariables(text: string): Record<string, string> {
  const pairs = text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => [line.slice(0, line.indexOf("=")), line.slice(line.indexOf("=") + 1)] as const)
    .filter(([name]) => name.length > 0);
  return Object.fromEntries(pairs);
}

const filled = (values: Record<string, string | boolean>) =>
  Object.fromEntries(Object.entries(values).filter(([, v]) => v !== "" && v !== false));

export function toCreate(card: ProviderCard, f: FormValues): AccountCreate {
  const keyless = f.mode === "keyless";
  return {
    provider: card.key,
    name: f.name.trim(),
    mode: f.mode,
    ...(card.key === "aws" && f.region ? { region: f.region } : {}),
    settings: filled(f.settings),
    credentials: keyless ? {} : (filled(f.credentials) as Record<string, string>),
    variables: parseVariables(f.variables),
    bindings: toBindings(f.rows),
  };
}

export type EditValues = Pick<FormValues, "name" | "region" | "settings" | "credentials" | "variables">;

export type AccountUpdate = {
  name?: string;
  region?: string;
  settings?: Record<string, string | boolean>;
  credentials?: Record<string, string>;
  variables?: Record<string, string>;
};

/** What the edit form starts from: public values only, secrets always blank. */
export const toEditValues = (account: Account): EditValues => ({
  name: account.name,
  region: account.region ?? "",
  settings: { ...account.settings },
  credentials: {},
  variables: "",
});

/**
 * The PATCH body: settings go whole (the API replaces them), credentials only those
 * typed (the API keeps the rest), variables only when some are typed (blank = keep).
 */
export function toUpdate(account: Account, f: EditValues): AccountUpdate {
  const name = f.name.trim();
  const credentials = filled(f.credentials) as Record<string, string>;
  const variables = parseVariables(f.variables);
  return {
    ...(name && name !== account.name ? { name } : {}),
    ...(f.region && f.region !== account.region ? { region: f.region } : {}),
    settings: filled(f.settings),
    ...(account.mode === "credentials" && Object.keys(credentials).length ? { credentials } : {}),
    ...(Object.keys(variables).length ? { variables } : {}),
  };
}
