"use client";

import { Button, Label, Select } from "@sld/ui";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import page from "@/features/appearance/ui/appearance.module.css";
import { useTranslations } from "@/lib/i18n-client";
import { isLocale, LOCALE_NAMES, LOCALES, type Locale } from "@/lib/locales";
import { saveWorkspaceLocale } from "../lib/settings-api";
import { useWorkspaces, WORKSPACES_KEY } from "../lib/use-workspaces";

const BROWSER = "";

function LanguageForm({ ws, initial }: { ws: string; initial: Locale | null }) {
  const t = useTranslations("language.settings");
  const queryClient = useQueryClient();
  const [choice, setChoice] = useState<string>(initial ?? BROWSER);
  const save = useMutation({
    mutationFn: () => saveWorkspaceLocale(ws, isLocale(choice) ? choice : null),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: WORKSPACES_KEY }),
  });
  const status: Record<string, string> = { error: t("failed"), success: t("saved") };
  return (
    <form className={page.section} onSubmit={(e) => (e.preventDefault(), save.mutate())}>
      <div className="flex max-w-sm flex-col gap-1.5">
        <Label htmlFor="workspace-locale">{t("legend")}</Label>
        <Select id="workspace-locale" onChange={(e) => setChoice(e.target.value)} value={choice}>
          <option value={BROWSER}>{t("browser")}</option>
          {LOCALES.map((locale) => (
            <option key={locale} lang={locale} value={locale}>
              {LOCALE_NAMES[locale]}
            </option>
          ))}
        </Select>
      </div>
      <div>
        <Button disabled={save.isPending} type="submit">
          {t("save")}
        </Button>
      </div>
      <p aria-live="polite" className={page.status} role="status">
        {status[save.status] ?? ""}
      </p>
    </form>
  );
}

/** Ajustes › Idioma: the language members see unless they pick their own. */
export function LanguageSettings() {
  const t = useTranslations("language.settings");
  const { current } = useWorkspaces();
  const initial = isLocale(current?.locale) ? current.locale : null;
  return (
    <div className={page.page}>
      <header className={page.header}>
        <h2 className={page.title}>{t("title")}</h2>
        <p className={page.help}>{t("intro")}</p>
      </header>
      {current && <LanguageForm initial={initial} key={`${current.slug}-${initial}`} ws={current.slug} />}
    </div>
  );
}
