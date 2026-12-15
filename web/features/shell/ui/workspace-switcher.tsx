"use client";

import Link from "next/link";
import { useRef } from "react";
import { Avatar } from "@sld/ui/avatar";
import { Check, ChevronsUpDown, Plus } from "lucide-react";
import { useSwitchWorkspace, useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import styles from "./sidebar-footer.module.css";

/** The active workspace; a menu to switch to another one or create a new one. */
export function WorkspaceSwitcher() {
  const t = useTranslations("shell.workspace");
  const { current, workspaces } = useWorkspaces();
  const switchTo = useSwitchWorkspace();
  const menu = useRef<HTMLDetailsElement>(null);
  const name = current?.name ?? t("loading");
  const choose = (slug: string) => {
    menu.current?.removeAttribute("open");
    if (slug !== current?.slug) switchTo.mutate(slug);
  };
  return (
    <details className={styles.user} ref={menu}>
      <summary aria-label={t("menu")} className={`${styles.workspace} ${styles.workspaceSummary}`}>
        <Avatar decorative name={name} shape="square" size={26} />
        <span className={`${styles.workspaceName} sld-hide-collapsed`}>{name}</span>
        <ChevronsUpDown aria-hidden className="sld-hide-collapsed" size={16} />
      </summary>
      <div className={styles.menuList}>
        {workspaces.map((workspace) => (
          <button
            aria-current={workspace.slug === current?.slug ? "true" : undefined}
            className={styles.menuItem}
            key={workspace.id}
            onClick={() => choose(workspace.slug)}
            type="button"
          >
            <Avatar decorative name={workspace.name} shape="square" size={20} />
            <span className={styles.workspaceName}>{workspace.name}</span>
            {workspace.slug === current?.slug ? <Check aria-hidden size={16} /> : null}
          </button>
        ))}
        <Link className={styles.menuItem} href="/onboarding">
          <Plus aria-hidden size={16} />
          {t("create")}
        </Link>
      </div>
    </details>
  );
}
