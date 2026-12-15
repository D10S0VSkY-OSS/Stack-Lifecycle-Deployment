import { z } from "zod";
import type { SettingItem } from "../types";

/** "a, b ,c" → ["a","b","c"]; empty entries dropped. */
export function splitList(raw: string): string[] {
  return raw.split(",").map((s) => s.trim()).filter(Boolean);
}

export const roleSchema = z.object({
  key: z.string().trim().regex(/^[A-Za-z0-9_-]{2,50}$/),
  label: z.string().trim().min(1).max(80),
  description: z.string().trim(),
  capabilities: z.array(z.string()),
});
export type RoleForm = z.infer<typeof roleSchema>;

/** Same policy as the API's PasswordValidator: 8+ chars, upper, digit, special. */
export const passwordSchema = z
  .object({
    passwd: z
      .string()
      .min(8, "minLength")
      .regex(/[A-Z]/, "upper")
      .regex(/[0-9]/, "number")
      .regex(/[^A-Za-z0-9]/, "special"),
    confirm: z.string(),
  })
  .refine((v) => v.passwd === v.confirm, { message: "mismatch", path: ["confirm"] });

export const integrationSchema = z.object({
  name: z.string().trim().min(1),
  provider: z.string().min(1),
  base_url: z.string().trim(),
  username: z.string().trim(),
  token: z.string(),
  squad: z.string(),
});
export type IntegrationForm = z.infer<typeof integrationSchema>;

/** Create sends the token; edit only sends it when a new one was typed (keeps the stored one). */
export function integrationPayload(form: IntegrationForm, editing: boolean) {
  const squads = splitList(form.squad);
  return {
    name: form.name.trim(),
    provider: form.provider,
    base_url: form.base_url.trim() || null,
    username: form.username.trim() || null,
    squad: squads.length ? squads : ["*"],
    ...(!editing || form.token ? { token: form.token } : {}),
  };
}

/** Flask order of the settings tabs; unknown categories follow in API order. */
const CATEGORY_ORDER = [
  "general", "openai", "anthropic", "litellm", "azure",
  "bedrock", "mcp", "eventing", "recommenders",
];

export function groupSettings(catalog: SettingItem[]): [string, SettingItem[]][] {
  const groups = new Map<string, SettingItem[]>();
  for (const item of catalog) groups.set(item.category, [...(groups.get(item.category) ?? []), item]);
  const rank = (c: string) => (CATEGORY_ORDER.includes(c) ? CATEGORY_ORDER.indexOf(c) : CATEGORY_ORDER.length);
  return [...groups.entries()].sort(([a], [b]) => rank(a) - rank(b));
}

/** Only non-blank values travel, as in Flask: a blank secret keeps the stored one. */
export function settingsValues(values: Record<string, string>): Record<string, string> {
  return Object.fromEntries(Object.entries(values).filter(([, v]) => v.trim()));
}
