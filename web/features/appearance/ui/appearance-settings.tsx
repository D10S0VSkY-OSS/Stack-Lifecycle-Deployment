"use client";

import { Button } from "@sld/ui";
import { Palette } from "lucide-react";
import { useEffect } from "react";
import { useTranslations } from "@/lib/i18n-client";
import { useAppearance } from "./appearance-provider";
import { useOpenAppearance } from "./appearance-drawer-context";
import styles from "./appearance.module.css";

/** "Apariencia" in settings: what it covers, and the drawer, opened on arrival. */
export function AppearanceSettings() {
  const t = useTranslations("appearance");
  const { canEdit } = useAppearance();
  const open = useOpenAppearance();
  useEffect(open, [open]);
  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <h2 className={styles.title}>{t("title")}</h2>
        <p className={styles.help}>{t("intro")}</p>
        <p className={styles.note}>{t(canEdit ? "shared" : "readOnly")}</p>
      </header>
      <div>
        <Button onClick={open} type="button">
          <Palette aria-hidden size={16} />
          {t("drawer.open")}
        </Button>
      </div>
    </div>
  );
}
