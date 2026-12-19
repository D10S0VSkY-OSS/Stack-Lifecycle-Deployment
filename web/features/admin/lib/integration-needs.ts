import type { IntegrationForm } from "./forms";

type Need = "required" | "optional";

/** What each provider asks for besides its token, and the page that creates one. */
interface Needs {
  base_url?: Need;
  username?: Need;
  /** Read by the platform itself; the others are only stored and tested. */
  git?: true;
  tokenPage?: (base: string) => string;
}

export const NEEDS: Record<string, Needs> = {
  github: { git: true, tokenPage: () => "https://github.com/settings/tokens/new?scopes=repo,workflow" },
  gitlab: {
    base_url: "optional",
    git: true,
    tokenPage: (base) =>
      `${base || "https://gitlab.com"}/-/user_settings/personal_access_tokens?name=kiboup-stacks&scopes=read_api,write_repository`,
  },
  jira: {
    base_url: "required",
    username: "required",
    tokenPage: () => "https://id.atlassian.com/manage-profile/security/api-tokens",
  },
  monday: {},
  grafana: { base_url: "required" },
  c3x: { base_url: "required" },
  agent: {},
};
export const PROVIDERS = Object.keys(NEEDS);

type Extra = "base_url" | "username";

/** A value stored before this provider stopped asking for it stays visible when editing. */
export const asks = (form: IntegrationForm, key: Extra, stored?: string | null) =>
  Boolean(NEEDS[form.provider]?.[key] || stored);

export const complete = (form: IntegrationForm) =>
  (["base_url", "username"] as const).every(
    (key) => NEEDS[form.provider]?.[key] !== "required" || form[key].trim() !== "",
  );

/** The page to create the token; none while a typed address is not a plain https one. */
export function tokenPage(form: IntegrationForm): string | null {
  const base = NEEDS[form.provider]?.base_url ? form.base_url.trim().replace(/\/+$/, "") : "";
  if (base && !/^https:\/\/[\w.:/-]+$/.test(base)) return null;
  return NEEDS[form.provider]?.tokenPage?.(base) ?? null;
}

/** What was typed for another provider before switching is not sent. */
export function onlyAsked(form: IntegrationForm): IntegrationForm {
  const kept = (key: Extra) => (asks(form, key) ? form[key] : "");
  return { ...form, base_url: kept("base_url"), username: kept("username") };
}
