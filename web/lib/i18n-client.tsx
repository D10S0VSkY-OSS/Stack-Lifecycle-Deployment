"use client";

import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { translate, type Values } from "./i18n";
import { DEFAULT_LOCALE, INTL_TAG, LOCALE_COOKIE, type Locale } from "./locales";

/** Values every message under this provider may read (today: the project term). */
const MessageValues = createContext<Values>({});

type LocaleState = {
  locale: Locale;
  /** The browser-level pick (sign-in page): a cookie, so the server renders it next time. */
  choose: (locale: Locale) => void;
  /** What the signed-in shell resolved (mine, workspace, browser); undefined: not known. */
  resolve: (locale: Locale | undefined) => void;
};

const LocaleContext = createContext<LocaleState>({
  locale: DEFAULT_LOCALE,
  choose: () => undefined,
  resolve: () => undefined,
});

const YEAR = 365 * 24 * 3600;

/** The UI language: the shell's resolved one once known, else the browser-level one the
 * server rendered with (cookie, then Accept-Language, then es). Keeps `<html lang>` right. */
export function LocaleProvider(props: { initial: Locale; children: React.ReactNode }) {
  const [browser, setBrowser] = useState(props.initial);
  const [resolved, resolve] = useState<Locale | undefined>();
  const locale = resolved ?? browser;
  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);
  const state = useMemo<LocaleState>(
    () => ({
      locale,
      resolve,
      choose: (next) => {
        document.cookie = `${LOCALE_COOKIE}=${next}; path=/; max-age=${YEAR}; samesite=lax`;
        setBrowser(next);
      },
    }),
    [locale],
  );
  return <LocaleContext.Provider value={state}>{props.children}</LocaleContext.Provider>;
}

export const useLocale = () => useContext(LocaleContext).locale;
export const useLocaleControl = () => useContext(LocaleContext);
/** The regional tag for Intl number and date formats in the UI language. */
export const useIntlTag = () => INTL_TAG[useLocale()];

export function MessageValuesProvider(props: { values: Values; children: React.ReactNode }) {
  const outer = useContext(MessageValues);
  return (
    <MessageValues.Provider value={{ ...outer, ...props.values }}>
      {props.children}
    </MessageValues.Provider>
  );
}

/** `t(key, values)` under one namespace, e.g. `useTranslations("assistant.notices")` (or
 * "" for full paths),
 * in the UI language with the provider's values (the workspace's term) filled in. */
export function useTranslations(namespace: string) {
  const shared = useContext(MessageValues);
  const locale = useLocale();
  return (key: string, values?: Values) =>
    translate(namespace ? `${namespace}.${key}` : key, { ...shared, ...values }, locale);
}

/** The provider's values, for messages built outside `useTranslations`. */
export const useMessageValues = () => useContext(MessageValues);
