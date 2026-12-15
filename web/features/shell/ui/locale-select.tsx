"use client";

import { Label, Select } from "@sld/ui";
import { useId } from "react";
import { useTranslations } from "@/lib/i18n-client";
import { isLocale, LOCALE_NAMES, LOCALES, type Locale } from "@/lib/locales";

type Props = {
  value: Locale;
  onChange: (locale: Locale) => void;
  disabled?: boolean;
  className?: string;
};

/** A labelled list of the UI languages, each named in its own language. */
export function LocaleSelect({ value, onChange, disabled, className }: Props) {
  const t = useTranslations("language");
  const id = useId();
  return (
    <div className={className}>
      <Label htmlFor={id}>{t("menu")}</Label>
      <Select
        disabled={disabled}
        id={id}
        lang={value}
        onChange={(e) => isLocale(e.target.value) && onChange(e.target.value)}
        value={value}
      >
        {LOCALES.map((locale) => (
          <option key={locale} lang={locale} value={locale}>
            {LOCALE_NAMES[locale]}
          </option>
        ))}
      </Select>
    </div>
  );
}
