"use client";

import { Button } from "@sld/ui";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import page from "@/features/appearance/ui/appearance.module.css";
import { useTranslations } from "@/lib/i18n-client";
import { saveWorkspaceView } from "../lib/settings-api";
import type { CloudView } from "../lib/use-cloud-view";
import { useWorkspaces, WORKSPACES_KEY } from "../lib/use-workspaces";
import styles from "./term-picker.module.css";

const VIEWS = [
  { id: "unified", help: "unifiedHelp" },
  { id: "per_provider", help: "perProviderHelp" },
] as const;

function ViewForm({ ws, initial }: { ws: string; initial: CloudView }) {
  const t = useTranslations("clouds");
  const queryClient = useQueryClient();
  const [view, setView] = useState<CloudView>(initial);
  const save = useMutation({
    mutationFn: () => saveWorkspaceView(ws, view),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: WORKSPACES_KEY }),
  });
  const status: Record<string, string> = {
    error: t("settings.failed"),
    success: t("settings.saved"),
  };
  return (
    <form className={page.section} onSubmit={(e) => (e.preventDefault(), save.mutate())}>
      <fieldset className={styles.group}>
        <legend className="sr-only">{t("settings.title")}</legend>
        <div className={styles.presets}>
          {VIEWS.map(({ id, help }) => (
            <label className={styles.card} key={id}>
              <input
                checked={view === id}
                className={styles.input}
                name="cloud-view"
                onChange={() => setView(id)}
                type="radio"
                value={id}
              />
              <span className={styles.name}>{t(`view.${id}`)}</span>
              <span className={styles.example}>{t(`settings.${help}`)}</span>
            </label>
          ))}
        </div>
      </fieldset>
      <div>
        <Button disabled={save.isPending} type="submit">
          {t("settings.save")}
        </Button>
      </div>
      <p aria-live="polite" className={page.status} role="status">
        {status[save.status] ?? ""}
      </p>
    </form>
  );
}

/** Ajustes › Vista: the deployments view members get unless they pick their own. */
export function CloudViewSettings() {
  const t = useTranslations("clouds.settings");
  const { current } = useWorkspaces();
  return (
    <div className={page.page}>
      <header className={page.header}>
        <h2 className={page.title}>{t("title")}</h2>
        <p className={page.help}>{t("intro")}</p>
      </header>
      {current && (
        <ViewForm
          initial={current.cloud_view ?? "unified"}
          key={current.cloud_view}
          ws={current.slug}
        />
      )}
    </div>
  );
}
