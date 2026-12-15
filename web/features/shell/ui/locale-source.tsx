"use client";

import { useEffect } from "react";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useLocaleControl } from "@/lib/i18n-client";
import { isLocale } from "@/lib/locales";
import { useMe } from "../lib/use-me";

/** The signed-in shell's language, as the API resolves it: mine, else the workspace's
 * default, else the browser's. Until it is known the server-rendered one stays. */
export function LocaleSource() {
  const { resolve } = useLocaleControl();
  const { current } = useWorkspaces();
  const { data: me } = useMe();
  const found = current?.effective_locale ?? me?.effective_locale;
  const locale = isLocale(found) ? found : undefined;
  useEffect(() => resolve(locale), [locale, resolve]);
  useEffect(() => () => resolve(undefined), [resolve]);
  return null;
}
