import type { NavItem } from "@/features/shell/ui/breadcrumb";

const some = (permission: string) => ({ permission });
const whole = (permission: string) => ({ permission, workspace: true });

/** Sections that take one sidebar entry and show their pages as tabs; needs: what
 *  each page's API asks (UX only). */
export const HUBS = {
  stacks: {
    label: "stacks",
    icon: "stacks",
    pages: [
      { href: "/stacks", icon: "stacks", label: "stacks", group: "workspace", needs: some("stacks:read") },
      { href: "/blueprints", icon: "stacks", label: "blueprints", group: "workspace", needs: some("stacks:read") },
    ],
  },
  workflows: {
    label: "workflows",
    icon: "forward",
    pages: [
      { href: "/workflows", icon: "forward", label: "workflows", group: "workspace", needs: some("workflows:read") },
      { href: "/schedules", icon: "schedules", label: "schedules", group: "workspace", needs: some("schedules:read") },
    ],
  },
  integrations: {
    label: "integrations",
    icon: "integrations",
    pages: [
      { href: "/integrations", icon: "integrations", label: "integrations", group: "cloud", needs: whole("integrations:read") },
      { href: "/webhooks", icon: "integrations", label: "webhooks", group: "cloud", needs: whole("integrations:read") },
    ],
  },
  security: {
    label: "security",
    icon: "scans",
    pages: [
      { href: "/scans", icon: "scans", label: "scans", group: "operate", needs: some("scans:read") },
      { href: "/policies", icon: "policies", label: "policies", group: "operate", needs: some("governance:read") },
    ],
  },
  finops: {
    label: "finops",
    icon: "finops",
    pages: [
      { href: "/finops", icon: "finops", label: "costs", group: "operate", needs: some("budgets:read") },
      { href: "/finops/policies", icon: "policies", label: "costPolicies", group: "operate", needs: some("governance:read") },
    ],
  },
  admin: {
    label: "administration",
    icon: "roles",
    pages: [
      // shortcut: platform admins are not told apart yet; members:write over the workspace stands in.
      { href: "/users", icon: "users", label: "users", group: "admin", needs: whole("members:write") },
      { href: "/tasks", icon: "tasks", label: "tasks", group: "admin", needs: some("deployments:read") },
      { href: "/activity", icon: "history", label: "activity", group: "admin", needs: whole("activity:read") },
      { href: "/members", icon: "users", label: "members", group: "admin", needs: whole("members:read") },
      { href: "/roles", icon: "roles", label: "roles", group: "admin", needs: whole("roles:read") },
    ],
  },
} as const satisfies Record<string, { label: string; icon: string; pages: readonly NavItem[] }>;

export type Hub = keyof typeof HUBS;
export type HubTab<H extends Hub> = (typeof HUBS)[H]["pages"][number]["label"];

const HUB_LIST: readonly { label: string; icon: string; pages: readonly NavItem[] }[] = Object.values(HUBS);

const hubOf = (item: NavItem) =>
  HUB_LIST.find((hub) => hub.pages.some((page) => page.href === item.href));

/** Each hub's visible pages folded into one entry, where its first visible page stood,
 *  lit on any of them. Search and crumbs keep every page. */
export function collapseHubs(visible: readonly NavItem[]): NavItem[] {
  return visible.flatMap((item) => {
    const hub = hubOf(item);
    if (!hub) return [item];
    const tabs = visible.filter((other) => hub.pages.some((page) => page.href === other.href));
    if (tabs[0] !== item) return [];
    return [{ ...item, icon: hub.icon, label: hub.label, match: tabs.map((tab) => tab.href) }];
  });
}
