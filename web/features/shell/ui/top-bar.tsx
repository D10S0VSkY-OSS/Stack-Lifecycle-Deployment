"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { ThemeToggle } from "@sld/ui";
import { IconButton } from "@sld/ui/icon-button";
import { SearchField } from "@sld/ui/search-field";
import { Bell, MoreHorizontal, ScrollText, Search } from "lucide-react";
import { useCallback, useState } from "react";
import { useUnread } from "@/features/assistant/ui/assistant-companion";
import { useMinimal } from "@/features/appearance/lib/use-painted-flavor";
import { useAssistantDock } from "@/features/assistant/ui/dock-context";
import { useLogsPanel } from "@/features/deploy-logs/ui/logs-context";
import { useTranslations } from "@/lib/i18n-client";
import { Breadcrumb, type NavItem } from "./breadcrumb";
import { useSearchShortcut } from "../lib/search-shortcut";
import { MinimalSearch } from "./search-overlay";
import styles from "./shell.module.css";

/** Search that lands on the Deployments board, filtered by the words typed. */
function DeploySearch({ open, onShortcut }: { open: boolean; onShortcut: () => void }) {
  const t = useTranslations("shell");
  useSearchShortcut(
    useCallback(() => {
      onShortcut();
      document.querySelector<HTMLInputElement>('form[role="search"] input[name="q"]')?.focus();
    }, [onShortcut]),
  );
  const router = useRouter();
  const query = useSearchParams().get("q") ?? "";
  return (
    <form
      action={(form) =>
        router.push(`/deploys?q=${encodeURIComponent(String(form.get("q") ?? ""))}`)
      }
      className={styles.search}
      data-open={open || undefined}
      role="search"
    >
      <SearchField
        autoFocus={open}
        defaultValue={query}
        key={`${query}-${open}`}
        label={t("search")}
        name="q"
        placeholder={t("search")}
      />
    </form>
  );
}

/** On phones only: on wider screens the bell lives in the sidebar's user card. */
function NoticesButton() {
  const t = useTranslations("shell");
  const dock = useAssistantDock();
  const unread = useUnread();
  return (
    <span className={`${styles.bell} ${styles.narrow}`}>
      <IconButton
        icon={<Bell size={18} strokeWidth={1.75} />}
        label={t("notices", { count: unread })}
        onClick={dock.showNotices}
        variant="outline"
      />
      {unread ? <span aria-hidden className={styles.bellCount} /> : null}
    </span>
  );
}

/** Live logs and theme: buttons on wide screens, an overflow menu on phones. */
function SecondaryActions() {
  const t = useTranslations("shell");
  const tl = useTranslations("layout");
  const logs = useLogsPanel();
  const theme = <ThemeToggle label={(next) => t(`themeTo.${next}`)} />;
  const logsButton = (
    <IconButton
      aria-controls="logs-panel"
      aria-expanded={logs?.open ?? false}
      icon={<ScrollText size={18} strokeWidth={1.75} />}
      label={tl("logs")}
      onClick={logs?.toggle}
      variant="outline"
    />
  );
  return (
    <>
      <span className={styles.wide}>
        {logsButton}
        {theme}
      </span>
      <details className={`${styles.more} ${styles.narrow}`}>
        <summary aria-label={t("more")} className={styles.moreButton} title={t("more")}>
          <MoreHorizontal aria-hidden size={18} strokeWidth={1.75} />
        </summary>
        <div className={styles.moreMenu}>
          {logsButton}
          {theme}
        </div>
      </details>
    </>
  );
}

/** The row above every page: where you are, search, notices, live logs and theme. */
export function TopBar({ nav }: { nav: readonly NavItem[] }) {
  const t = useTranslations("shell");
  const [searching, setSearching] = useState(false);
  // Minimal swaps the field for a word that opens a full-screen search.
  const minimal = useMinimal();
  const openSearch = useCallback(() => setSearching(true), []);
  return (
    <div className={styles.bar}>
      <Breadcrumb nav={nav} pathname={usePathname()} />
      <div className={styles.barActions}>
        {minimal ? (
          <MinimalSearch nav={nav} />
        ) : (
          <>
            <DeploySearch onShortcut={openSearch} open={searching} />
            <IconButton
              aria-expanded={searching}
              className={styles.narrow}
              icon={<Search size={18} strokeWidth={1.75} />}
              label={t("openSearch")}
              onClick={() => setSearching(!searching)}
              variant="outline"
            />
          </>
        )}
        <NoticesButton />
        <SecondaryActions />
      </div>
    </div>
  );
}
