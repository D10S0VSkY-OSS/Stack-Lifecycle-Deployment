"use client";

import Link from "next/link";
import { navLabel } from "@/features/shell/ui/breadcrumb";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useTranslations } from "@/lib/i18n-client";
import { HUBS, type Hub, type HubTab } from "../lib/nav-hubs";
import styles from "@/features/admin/ui/settings-tabs.module.css";

/** A sidebar section's pages as tabs, like Settings. */
export function HubTabs<H extends Hub>({ hub, active }: { hub: H; active: HubTab<H> }) {
  const t = useTranslations("shell");
  const can = usePermissions();
  const pages = HUBS[hub].pages.filter((page) => can(page.needs));
  if (pages.length < 2) return null;
  return (
    <nav aria-label={navLabel(t, HUBS[hub].label)} className={styles.tabs}>
      {pages.map((page) => (
        <Link
          aria-current={page.label === active ? "page" : undefined}
          className={styles.tab}
          href={page.href}
          key={page.href}
        >
          {navLabel(t, page.label)}
        </Link>
      ))}
    </nav>
  );
}
