"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Avatar } from "@sld/ui/avatar";
import { MY_AVATAR_SRC } from "@/features/members/lib/avatar";
import { Bell, ChevronUp, LogOut, Palette, UserCog, Users } from "lucide-react";
import { useUnread } from "@/features/assistant/ui/assistant-companion";
import { useAssistantDock } from "@/features/assistant/ui/dock-context";
import { useOpenAppearance } from "@/features/appearance/ui/appearance-drawer-context";
import { useTranslations } from "@/lib/i18n-client";
import { useMe } from "../lib/use-me";
import { useMyLocale } from "../lib/use-my-locale";
import { LocaleSelect } from "./locale-select";
import styles from "./sidebar-footer.module.css";

function NoticesBell() {
  const t = useTranslations("shell");
  const dock = useAssistantDock();
  const unread = useUnread();
  return (
    <button
      aria-label={t("notices", { count: unread })}
      className={styles.bell}
      data-close-drawer
      onClick={dock.showNotices}
      title={t("notices", { count: unread })}
      type="button"
    >
      <Bell aria-hidden size={18} strokeWidth={1.75} />
      {unread ? (
        <span aria-hidden className={styles.bellCount}>
          {unread > 99 ? "99+" : unread}
        </span>
      ) : null}
    </button>
  );
}

/** My language, saved on my account: it beats the workspace's default. */
function MyLanguage() {
  const t = useTranslations("language");
  const { locale, save } = useMyLocale();
  return (
    <>
      <LocaleSelect
        className={styles.menuLocale}
        disabled={save.isPending}
        onChange={(next) => save.mutate(next)}
        value={locale}
      />
      {save.isError ? (
        <p className={styles.menuLocale} role="alert">
          {t("failed")}
        </p>
      ) : null}
    </>
  );
}

function AccountMenu() {
  const t = useTranslations("shell.user");
  const router = useRouter();
  const openAppearance = useOpenAppearance();
  async function logout() {
    await fetch("/api/auth/login", { method: "DELETE" });
    router.replace("/auth/login");
  }
  return (
    <div className={styles.menuList}>
      <Link className={styles.menuItem} href="/account">
        <UserCog aria-hidden size={16} />
        {t("account")}
      </Link>
      <button
        className={styles.menuItem}
        onClick={(event) => {
          event.currentTarget.closest("details")?.removeAttribute("open");
          openAppearance();
        }}
        type="button"
      >
        <Palette aria-hidden size={16} />
        {t("appearance")}
      </button>
      <Link className={styles.menuItem} href="/users">
        <Users aria-hidden size={16} />
        {t("users")}
      </Link>
      <MyLanguage />
      <button className={styles.menuItem} onClick={() => void logout()} type="button">
        <LogOut aria-hidden size={16} />
        {t("logout")}
      </button>
    </div>
  );
}

/** Notices bell and the signed-in person (avatar, name, email) with the account menu. */
export function UserCard() {
  const t = useTranslations("shell.user");
  const { data: me } = useMe();
  const name = me?.fullname || me?.username || "…";
  return (
    <div className={styles.userRow}>
      <NoticesBell />
      <details className={styles.user}>
        <summary aria-label={t("menu")} className={styles.userSummary}>
          <Avatar
            decorative
            name={me?.username || name}
            size={32}
            src={me ? MY_AVATAR_SRC : undefined}
            tone="violet"
          />
          <span className={`${styles.userText} sld-hide-collapsed`}>
            <span className={styles.userName}>{name}</span>
            {me?.email ? <span className={styles.userEmail}>{me.email}</span> : null}
          </span>
          <ChevronUp aria-hidden className={`${styles.chevron} sld-hide-collapsed`} size={16} />
        </summary>
        <AccountMenu />
      </details>
    </div>
  );
}
