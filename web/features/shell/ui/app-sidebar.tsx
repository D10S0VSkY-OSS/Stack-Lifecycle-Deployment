"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Sidebar, SidebarBrand, SidebarLink, SidebarSection } from "@sld/ui";
import { BrandIcon, BrandMark } from "@sld/ui/brand";
import { useAppearance } from "@/features/appearance/ui/appearance-provider";
import {
  countStages,
  useDeployStages,
  useDeployments,
} from "@/features/deployments/lib/use-deployments";
import { useTranslations } from "@/lib/i18n-client";
import { navLabel, NAV_GROUPS, type NavItem } from "./breadcrumb";
import { UserCard } from "./user-card";
import { WorkspaceSwitcher } from "./workspace-switcher";

const isActive = (href: string, pathname: string) =>
  href === "/" ? pathname === "/" : pathname.startsWith(href);
const lit = (item: NavItem, pathname: string) =>
  (item.match ?? [item.href]).some((href) => isActive(href, pathname));

/** Failed deployments, shown as a count next to "Deployments". */
function useFailedCount() {
  const deploys = useDeployments().data ?? [];
  return countStages(useDeployStages(deploys)).failed;
}

/** The kiboUp Cloudstack AI mark or the workspace's own logo, with its platform name. */
function Brand() {
  const { branding, logoUrl: src } = useAppearance();
  const icon = src ? (
    // eslint-disable-next-line @next/next/no-img-element -- served by our API, already small
    <img alt="" src={src} />
  ) : (
    <BrandMark size={28} />
  );
  // Our own name reads "Cloudstack AI" with "kiboUp" under it; a workspace brand keeps both below.
  const subtitle = branding.name ? "kiboUp Cloudstack AI" : "kiboUp";
  return <SidebarBrand icon={icon} subtitle={subtitle} title={branding.name ?? "Cloudstack AI"} />;
}

export function AppSidebar({ nav }: { nav: readonly NavItem[] }) {
  const t = useTranslations("shell");
  const pathname = usePathname();
  const failed = useFailedCount();
  const footer = (
    <>
      <WorkspaceSwitcher />
      <UserCard />
    </>
  );
  return (
    <Sidebar
      autoCollapse
      brand={<Brand />}
      footer={footer}
      labels={{ main: t("nav"), open: t("openMenu"), expand: t("expand"), collapse: t("collapse") }}
      storageKey="csw-sidebar"
    >
      {NAV_GROUPS.map((group) => (
        <SidebarSection key={group} label={t(`groups.${group}`)}>
          {nav
            .filter((item) => item.group === group)
            .map((item) => (
              <SidebarLink
                active={lit(item, pathname)}
                // eslint-disable-next-line @typescript-eslint/no-explicit-any -- bridges the lib's and the app's @types/react
                as={Link as any}
                badge={item.href === "/deploys" ? failed : undefined}
                badgeLabel={t("failedBadge", { count: failed })}
                href={item.href}
                icon={<BrandIcon name={item.icon} size={20} />}
                key={item.href}
                label={navLabel(t, item.label)}
              />
            ))}
        </SidebarSection>
      ))}
    </Sidebar>
  );
}
