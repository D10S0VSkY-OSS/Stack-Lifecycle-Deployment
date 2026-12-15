"use client";

import Link from "next/link";
import { useEffect, type ReactNode } from "react";
import { type Values } from "@/lib/i18n";
import { useTranslations } from "@/lib/i18n-client";
import { appHref } from "../../lib/app-routes";
import { runUiAction, type UiAction } from "../../lib/ui-actions";
import { parseJson, UiActionSchema } from "../../lib/ui-tools";
import { useUiActionDeps } from "../../lib/use-ui-action-deps";
import { DebugTool } from "./debug-tool";
import type { ToolProps } from "./tool-props";
import styles from "./tools.module.css";

type T = (key: string, values?: Values) => string;

function NavigateCard({ action, t }: { action: UiAction; t: T }) {
  const href = appHref(String(action.path ?? ""));
  if (!href) return null;
  return (
    <>
      <p className={styles.title}>
        {t("navigateTo", { place: String(action.title || href) })}
      </p>
      <Link className={styles.link} href={href}>
        {href}
      </Link>
    </>
  );
}

const THEME_TEXT: Record<string, string> = {
  dark: "themeDark",
  light: "themeLight",
};

/** What the person sees for each action, so every change of view is visible. */
const CARDS: Record<string, (action: UiAction, t: T, button: T) => ReactNode> =
  {
    navigate: (action, t) => <NavigateCard action={action} t={t} />,
    toggle_theme: (action, t) => (
      <p className={styles.title}>
        {t(THEME_TEXT[String(action.theme)] ?? "themeFlip")}
      </p>
    ),
    highlight: (action, t, button) => (
      <p className={styles.title}>
        {t("highlight", { button: button(String(action.target)) })}
      </p>
    ),
  };

/** A UI action of the assistant: run once when it arrives live, shown as a small card. */
export function UiActionCard(props: ToolProps) {
  const t = useTranslations("assistant.tools.ui");
  const button = useTranslations("deploys.actions");
  const deps = useUiActionDeps();
  const text = props.result?.error ? undefined : props.result?.text;
  const { claimLive } = props;
  useEffect(() => {
    const action = parseJson(UiActionSchema, text);
    // Only a live result acts; history replays just show the card.
    if (action && claimLive?.()) runUiAction(action, deps);
  }, [text, claimLive, deps]);
  if (!props.result) return null;
  const action = parseJson(UiActionSchema, text);
  const body =
    action && Object.hasOwn(CARDS, action.action)
      ? CARDS[action.action]?.(action, t, button)
      : null;
  if (!body) return <DebugTool {...props} />;
  return <li className={styles.card}>{body}</li>;
}
