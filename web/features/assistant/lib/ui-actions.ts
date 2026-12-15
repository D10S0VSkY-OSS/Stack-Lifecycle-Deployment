/**
 * UI actions the assistant asks for (`ui_navigate`, `ui_toggle_theme`…): the tool result
 * names an action and the web runs it for the person through this table. Every action
 * is checked again here; unknown or invalid ones are refused and logged.
 */
import { appHref } from "./app-routes";

export type Theme = "light" | "dark";
export type UiAction = Record<string, unknown> & { action?: unknown };

export type UiActionDeps = {
  push: (href: string) => void;
  /** No theme flips the current one. */
  setTheme: (theme?: Theme) => void;
  highlight: (target: string) => void;
};

const THEMES: readonly Theme[] = ["light", "dark"];
/** Deployment buttons the assistant may point at; the person clicks them. */
export const HIGHLIGHT_TARGETS = [
  "plan", "redeploy", "edit", "drift", "outputs", "resources", "destroy", "delete",
] as const; // prettier-ignore

type Handler = (payload: UiAction, deps: UiActionDeps) => boolean;

function navigate(payload: UiAction, deps: UiActionDeps): boolean {
  const href = appHref(String(payload.path ?? ""));
  if (href) deps.push(href);
  return href !== null;
}

function toggleTheme(payload: UiAction, deps: UiActionDeps): boolean {
  if (payload.theme == null) return (deps.setTheme(), true);
  const theme = THEMES.find((value) => value === payload.theme);
  if (theme) deps.setTheme(theme);
  return Boolean(theme);
}

function highlight(payload: UiAction, deps: UiActionDeps): boolean {
  const target = HIGHLIGHT_TARGETS.find((value) => value === payload.target);
  if (target) deps.highlight(target);
  return Boolean(target);
}

const HANDLERS = new Map<string, Handler>([
  ["navigate", navigate],
  ["toggle_theme", toggleTheme],
  ["highlight", highlight],
]);

/** Runs one action; false (and a console warning) when it is unknown or invalid. */
export function runUiAction(
  payload: UiAction | null,
  deps: UiActionDeps,
): boolean {
  const name = payload?.action;
  const handler = typeof name === "string" ? HANDLERS.get(name) : undefined;
  const done = Boolean(payload && handler?.(payload, deps));
  if (!done) console.warn("assistant: refused UI action", name);
  return done;
}
