"use client";

import Link from "next/link";
import { useAppearance } from "@/features/appearance/ui/appearance-provider";
import type { Needs } from "@/features/workspaces/lib/use-permissions";
import { useTranslations } from "@/lib/i18n-client";
import styles from "./breadcrumb.module.css";

/** Sidebar sections, in order. */
export const NAV_GROUPS = ["workspace", "cloud", "operate", "admin", "help"] as const;
export type NavGroup = (typeof NAV_GROUPS)[number];

/** match: the paths that light the entry up in the sidebar; href alone by default. */
export type NavItem = {
  href: string;
  icon: string;
  label: string;
  group: NavGroup;
  needs?: Needs;
  match?: readonly string[];
};

type Translate = ReturnType<typeof useTranslations>;

/** A nav item's label (its key under shell.navLabels) in the UI language. */
export const navLabel = (t: Translate, label: string) => t(`navLabels.${label}`);

/** Known sub-pages read in the UI language; ids and names stay as they are. */
function crumbLabel(t: Translate, part: string) {
  const key = `crumbs.${part}`;
  const text = t(key);
  return text === `shell.${key}` ? decodeURIComponent(part) : text;
}

/** "kiboUp Cloudstack AI / Section / sub-page", from the URL and the navigation labels. */
export function Breadcrumb({ nav, pathname }: { nav: readonly NavItem[]; pathname: string }) {
  const t = useTranslations("shell");
  const platform = useAppearance().branding.name ?? "kiboUp Cloudstack AI";
  const [section, ...rest] = pathname.split("/").filter(Boolean);
  const item = nav.find((entry) => entry.href === `/${section ?? ""}`);
  const crumbs = [
    { label: platform, href: "/" },
    { label: item ? navLabel(t, item.label) : (section ?? ""), href: item?.href },
    ...rest.map((part) => ({
      label: crumbLabel(t, part),
      href: undefined,
    })),
  ];
  return (
    <nav aria-label={t("breadcrumb")}>
      <ol className={styles.crumbs}>
        {crumbs.map((crumb, index) => (
          <li key={`${crumb.label}-${index}`}>
            {index < crumbs.length - 1 && crumb.href ? (
              <Link href={crumb.href}>{crumb.label}</Link>
            ) : (
              <span aria-current="page">{crumb.label}</span>
            )}
          </li>
        ))}
      </ol>
    </nav>
  );
}
