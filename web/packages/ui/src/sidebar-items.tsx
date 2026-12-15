"use client";

import { useContext, type ElementType, type ReactNode } from "react";
import { SidebarContext } from "./sidebar-context";

export function SidebarBrand({
  icon,
  title,
  subtitle,
}: {
  icon?: ReactNode;
  title: ReactNode;
  subtitle?: ReactNode;
}) {
  return (
    <div className="sld-brand">
      {icon ? <span className="sld-brand-icon">{icon}</span> : null}
      <div className="sld-hide-collapsed">
        <div className="sld-brand-title">{title}</div>
        {subtitle ? <div className="sld-brand-subtitle">{subtitle}</div> : null}
      </div>
    </div>
  );
}

export function SidebarSection({ label, children }: { label?: ReactNode; children: ReactNode }) {
  return (
    <div className="sld-section">
      {label ? <div className="sld-section-label sld-hide-collapsed">{label}</div> : null}
      {children}
    </div>
  );
}

type SidebarLinkProps = {
  as?: ElementType;
  href: string;
  icon?: ReactNode;
  label: string;
  active?: boolean;
  /** A small count on the right (failed runs, pending items); hidden when 0. */
  badge?: number;
  badgeLabel?: string;
};

/** A sidebar entry that runs an action ("Nuevo chat") instead of following a link. */
export function SidebarAction({
  icon,
  label,
  onClick,
}: {
  icon?: ReactNode;
  label: string;
  onClick: () => void;
}) {
  const collapsed = useContext(SidebarContext);
  return (
    <button
      aria-label={collapsed ? label : undefined}
      className="sld-link"
      data-close-drawer
      onClick={onClick}
      title={collapsed ? label : undefined}
      type="button"
    >
      {icon ? <span className="sld-link-icon">{icon}</span> : null}
      <span className="sld-link-label sld-hide-collapsed">{label}</span>
    </button>
  );
}

export function SidebarLink({
  as,
  href,
  icon,
  label,
  active,
  badge,
  badgeLabel,
}: SidebarLinkProps) {
  const collapsed = useContext(SidebarContext);
  const Tag = as ?? "a";
  const count = badge ? (
    <span aria-label={badgeLabel} className="sld-link-badge">
      {badge}
    </span>
  ) : null;
  return (
    <Tag
      aria-current={active ? "page" : undefined}
      aria-label={collapsed ? label : undefined}
      className="sld-link"
      data-active={Boolean(active)}
      href={href}
      title={collapsed ? label : undefined}
    >
      {icon ? <span className="sld-link-icon">{icon}</span> : null}
      <span className="sld-link-label sld-hide-collapsed">{label}</span>
      {count}
    </Tag>
  );
}
