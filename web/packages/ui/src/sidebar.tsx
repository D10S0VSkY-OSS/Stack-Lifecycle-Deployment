"use client";

import { Menu, PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { useContext, useEffect, useState, type MouseEvent, type ReactNode } from "react";

import { SidebarContext } from "./sidebar-context";

/** True while the sidebar shows the icon rail. */
export const useSidebarCollapsed = () => useContext(SidebarContext);

export type SidebarLabels = { main: string; open: string; expand: string; collapse: string };
const DEFAULT_LABELS: SidebarLabels = {
  main: "Main",
  open: "Open menu",
  expand: "Expand sidebar",
  collapse: "Collapse sidebar",
};

function useCollapsed(storageKey: string, autoCollapse?: boolean) {
  const [collapsed, setCollapsed] = useState(false);
  useEffect(() => {
    const saved = localStorage.getItem(storageKey);
    if (saved !== null) setCollapsed(saved === "1");
    else if (autoCollapse && innerWidth < 1200) setCollapsed(true);
  }, [storageKey, autoCollapse]);
  const toggle = () => {
    setCollapsed(!collapsed);
    localStorage.setItem(storageKey, collapsed ? "0" : "1");
  };
  return [collapsed, toggle] as const;
}

/** The drawer closes when a link or a `data-close-drawer` action is used, not on any click
 * (menus inside stay usable). */
function closeOnLink(event: MouseEvent, setOpen: (open: boolean) => void) {
  if ((event.target as HTMLElement).closest("a, [data-close-drawer]")) setOpen(false);
}

type SidebarProps = {
  brand?: ReactNode;
  children: ReactNode;
  /** Pinned under the navigation: summary cards, the user block. */
  footer?: ReactNode;
  storageKey?: string;
  autoCollapse?: boolean;
  labels?: Partial<SidebarLabels>;
};

export function Sidebar({
  brand,
  children,
  footer,
  storageKey = "sld-sidebar",
  autoCollapse,
  labels,
}: SidebarProps) {
  const [collapsed, toggle] = useCollapsed(storageKey, autoCollapse);
  const [mobileOpen, setMobileOpen] = useState(false);
  const text = { ...DEFAULT_LABELS, ...labels };
  const Toggle = collapsed ? PanelLeftOpen : PanelLeftClose;
  return (
    <SidebarContext.Provider value={collapsed}>
      <button
        aria-expanded={mobileOpen}
        aria-label={text.open}
        className="sld-btn sld-btn-outline sld-mobile-toggle"
        onClick={() => setMobileOpen(!mobileOpen)}
        type="button"
      >
        <Menu aria-hidden size={18} />
      </button>
      <nav
        aria-label={text.main}
        className="sld-sidebar"
        data-collapsed={collapsed}
        data-mobile-open={mobileOpen}
        onClick={(event) => closeOnLink(event, setMobileOpen)}
      >
        <div className="sld-sidebar-head">
          {brand}
          <button
            aria-label={collapsed ? text.expand : text.collapse}
            className="sld-sidebar-toggle"
            onClick={toggle}
            title={collapsed ? text.expand : text.collapse}
            type="button"
          >
            <Toggle aria-hidden size={18} strokeWidth={1.75} />
          </button>
        </div>
        <div className="sld-sidebar-scroll">{children}</div>
        {footer ? <div className="sld-sidebar-footer">{footer}</div> : null}
      </nav>
    </SidebarContext.Provider>
  );
}

export { SidebarAction, SidebarBrand, SidebarLink, SidebarSection } from "./sidebar-items";
