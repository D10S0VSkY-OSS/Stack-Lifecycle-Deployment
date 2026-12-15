"use client";

import { Suspense } from "react";
import { AppearanceDrawerProvider } from "@/features/appearance/ui/appearance-drawer-context";
import { WorkspaceBrandingSource } from "@/features/appearance/ui/workspace-branding-source";
import { AssistantCompanion } from "@/features/assistant/ui/assistant-companion";
import { AssistantDockProvider } from "@/features/assistant/ui/dock-context";
import { LogsProvider } from "@/features/deploy-logs/ui/logs-context";
import { LogsPanel } from "@/features/deploy-logs/ui/logs-panel";
import { AppSidebar } from "@/features/shell/ui/app-sidebar";
import type { NavItem } from "@/features/shell/ui/breadcrumb";
import { LocaleSource } from "@/features/shell/ui/locale-source";
import { MinimalReveal } from "@/features/shell/ui/minimal-reveal";
import { TopBar } from "@/features/shell/ui/top-bar";
import { WebMcpBridge } from "@/features/webmcp/ui/webmcp-bridge";
import { ProjectTermSource } from "@/features/workspaces/ui/project-term-source";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { WorkspaceGate } from "@/features/workspaces/ui/workspace-gate";
import { DOCS_URL } from "@/lib/docs-url";
import { collapseHubs, HUBS } from "@/features/shell/lib/nav-hubs";
import { AppShell } from "@sld/ui";

const some = (permission: string) => ({ permission });
const whole = (permission: string) => ({ permission, workspace: true });

/** label: the key under shell.navLabels; needs: what its page's API asks (UX only). */
const NAV: readonly NavItem[] = [
  { href: "/", icon: "overview", label: "overview", group: "workspace" },
  { href: "/deploys", icon: "deployments", label: "deployments", group: "workspace", needs: some("deployments:read") },
  { href: "/stacks", icon: "stacks", label: "stacks", group: "workspace", needs: some("stacks:read") },
  ...HUBS.workflows.pages,
  { href: "/providers", icon: "providers", label: "providers", group: "cloud", needs: whole("cloud-accounts:read") },
  { href: "/clusters", icon: "clusters", label: "clusters", group: "cloud", needs: whole("clusters:read") },
  { href: "/integrations", icon: "integrations", label: "integrations", group: "cloud", needs: whole("integrations:read") },
  ...HUBS.security.pages,
  ...HUBS.finops.pages,
  ...HUBS.admin.pages,
  { href: "/settings", icon: "config", label: "settings", group: "admin" },
  { href: "/account", icon: "account", label: "account", group: "help" },
  { href: DOCS_URL, icon: "docs", label: "docs", group: "help" },
];

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const can = usePermissions();
  // Without workspace settings, Settings opens on each person's own language and view.
  const personal = (item: NavItem) =>
    item.href === "/settings" && !can(whole("workspace:manage"))
      ? { ...item, href: "/settings/language" }
      : item;
  const nav = NAV.filter((item) => can(item.needs)).map(personal);
  // Each section shows once, its pages as tabs; search and crumbs keep every page.
  const sidebar = collapseHubs(nav);
  return (
    <ProjectTermSource>
      <LogsProvider>
        <WorkspaceGate />
        <LocaleSource />
        <WorkspaceBrandingSource />
        <AssistantDockProvider>
          <AppearanceDrawerProvider>
          <AppShell sidebar={<AppSidebar nav={sidebar} />}>
            <div className="sld-workspace">
              <div className="min-w-0 flex-1">
                <div className="mx-auto flex max-w-[1400px] flex-col gap-5 p-4 sm:px-8 sm:py-6">
                  <Suspense>
                    <TopBar nav={nav} />
                  </Suspense>
                  {/* Room under the last control so the floating assistant (72px, 24px from the corner) never covers it. */}
                  <div className="min-w-0 pb-28">{children}</div>
                </div>
              </div>
              <LogsPanel />
            </div>
          </AppShell>
          <AssistantCompanion />
          <WebMcpBridge />
          <MinimalReveal />
          </AppearanceDrawerProvider>
        </AssistantDockProvider>
      </LogsProvider>
    </ProjectTermSource>
  );
}
