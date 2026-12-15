"use client";

import Link from "next/link";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useTranslations } from "@/lib/i18n-client";
import styles from "./settings-tabs.module.css";

const MANAGE = { permission: "workspace:manage", workspace: true };
/** needs: what the tab's API asks (UX only); views and language are each person's own. */
const TABS = [
  { id: "general", href: "/settings", needs: MANAGE },
  { id: "appearance", href: "/settings/appearance", needs: { permission: "branding:write", workspace: true } },
  { id: "projects", href: "/settings/projects", needs: { permission: "projects:write", workspace: true } },
  { id: "terminology", href: "/settings/terminology", needs: MANAGE },
  { id: "views", href: "/settings/views" },
  { id: "language", href: "/settings/language" },
] as const;

/** The settings sub-pages: platform configuration and appearance. */
export function SettingsTabs({ active }: { active: (typeof TABS)[number]["id"] }) {
  const t = useTranslations("appearance.tabs");
  const can = usePermissions();
  return (
    <nav aria-label={t("label")} className={styles.tabs}>
      {TABS.filter((tab) => !("needs" in tab) || can(tab.needs)).map((tab) => (
        <Link
          aria-current={tab.id === active ? "page" : undefined}
          className={styles.tab}
          href={tab.href}
          key={tab.id}
        >
          {t(tab.id)}
        </Link>
      ))}
    </nav>
  );
}
