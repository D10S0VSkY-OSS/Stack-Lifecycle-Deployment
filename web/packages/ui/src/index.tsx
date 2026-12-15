"use client";

import { useReveal } from "./use-reveal";
import {
  createContext,
  useContext,
  useState,
  type ButtonHTMLAttributes,
  type HTMLAttributes,
  type InputHTMLAttributes,
  type LabelHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";

const cx = (...parts: (string | false | null | undefined)[]) => parts.filter(Boolean).join(" ");

export type ButtonVariant =
  | "default"
  | "primary"
  | "cta"
  | "destructive"
  | "outline"
  | "secondary"
  | "pastel"
  | "ghost";
const VARIANT_CLASS: Partial<Record<ButtonVariant, string>> = { primary: "default", pastel: "secondary" };

export function Button({
  variant = "default",
  size = "default",
  className,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: "default" | "sm" | "small";
}) {
  return (
    <button
      className={cx(
        "sld-btn",
        `sld-btn-${VARIANT_CLASS[variant] ?? variant}`,
        size !== "default" && "sld-btn-sm",
        className,
      )}
      {...props}
    />
  );
}

export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cx("sld-card", className)} {...props} />;
}

export function Badge({
  variant = "default",
  className,
  ...props
}: HTMLAttributes<HTMLSpanElement> & { variant?: "default" | "secondary" | "destructive" | "outline" | "success" | "warning" }) {
  return <span className={cx("sld-badge", variant !== "default" && `sld-badge-${variant}`, className)} {...props} />;
}

export function Label({ className, ...props }: LabelHTMLAttributes<HTMLLabelElement>) {
  return <label className={cx("sld-label", className)} {...props} />;
}

export function Input({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return <input className={cx("sld-input", className)} {...props} />;
}

export function Select({ className, ...props }: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select className={cx("sld-input sld-select", className)} {...props} />;
}

/** Multi-line input; `code` switches to a monospace editor for JSON and logs. */
export function Textarea({
  className,
  code,
  ...props
}: TextareaHTMLAttributes<HTMLTextAreaElement> & { code?: boolean }) {
  return (
    <textarea
      className={cx("sld-input sld-textarea", code && "sld-textarea-code", className)}
      spellCheck={code ? false : undefined}
      {...props}
    />
  );
}

export function Switch({
  id,
  checked,
  onCheckedChange,
  disabled,
}: {
  /** Lets a `<label htmlFor>` name the switch. */
  id?: string;
  checked: boolean;
  onCheckedChange?: (value: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <button
      id={id}
      aria-checked={checked}
      className="sld-switch"
      disabled={disabled}
      onClick={() => onCheckedChange?.(!checked)}
      role="switch"
      type="button"
    />
  );
}

export type Column<T> = {
  key: string;
  header: ReactNode;
  width?: string;
  align?: "left" | "center" | "right";
  render?: (row: T) => ReactNode;
};

/** A table with infinite scroll: rows show in steps as the reader scrolls, and
 *  `onEndReached` asks for the next server page while `hasMore`. */
export function DataTable<T>({
  columns,
  data,
  getRowKey,
  emptyLabel = "No data",
  hoverable,
  hasMore,
  onEndReached,
}: {
  columns: Column<T>[];
  data: T[] | undefined;
  getRowKey: (row: T, index: number) => string | number;
  emptyLabel?: ReactNode;
  hoverable?: boolean;
  hasMore?: boolean;
  onEndReached?: () => void;
}) {
  const all = data ?? [];
  const reveal = useReveal(all.length, { hasMore, onEndReached });
  const rows = all.slice(0, reveal.limit);
  return (
    <div className="sld-table-wrap">
      <table className={cx("sld-table", hoverable && "sld-table-hover")}>
        <thead>
          <tr>
            {columns.map((c, i) => (
              <th key={`${c.key}-${i}`} style={{ width: c.width, textAlign: c.align }}>
                {c.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 ? (
            <tr>
              <td colSpan={columns.length} style={{ textAlign: "center", color: "var(--muted-foreground)" }}>
                {emptyLabel}
              </td>
            </tr>
          ) : (
            rows.map((row, index) => (
              <tr key={getRowKey(row, index)}>
                {columns.map((c, i) => (
                  <td key={`${c.key}-${i}`} style={{ textAlign: c.align }}>
                    {c.render ? c.render(row) : String((row as Record<string, unknown>)[c.key] ?? "")}
                  </td>
                ))}
              </tr>
            ))
          )}
        </tbody>
      </table>
      {reveal.pending ? <div aria-hidden className="sld-table-sentinel" ref={reveal.sentinel} /> : null}
    </div>
  );
}

export function AmbientBackground({
  className,
  intensity,
  children,
}: {
  className?: string;
  intensity?: "subtle" | "normal";
  children?: ReactNode;
}) {
  return (
    <div className={className} style={{ position: "relative", overflow: "hidden" }}>
      <div aria-hidden className={cx("sld-ambient", intensity === "subtle" && "sld-ambient-subtle")} />
      <div style={{ position: "relative", zIndex: 1, width: "100%" }}>{children}</div>
    </div>
  );
}

const TabsContext = createContext<{ value: string; setValue: (v: string) => void }>({
  value: "",
  setValue: () => {},
});

export function Tabs({ defaultValue, children }: { defaultValue: string; children: ReactNode }) {
  const [value, setValue] = useState(defaultValue);
  return <TabsContext.Provider value={{ value, setValue }}>{children}</TabsContext.Provider>;
}

export function TabsList({ children }: { children: ReactNode }) {
  return (
    <div className="sld-tabs" role="tablist">
      {children}
    </div>
  );
}

export function TabsTrigger({ value, children }: { value: string; children: ReactNode }) {
  const tabs = useContext(TabsContext);
  const selected = tabs.value === value;
  return (
    <button aria-selected={selected} className="sld-tab" onClick={() => tabs.setValue(value)} role="tab" type="button">
      {children}
    </button>
  );
}

export function TabsContent({ value, className, children }: { value: string; className?: string; children: ReactNode }) {
  const tabs = useContext(TabsContext);
  return tabs.value === value ? (
    <div className={className} role="tabpanel">
      {children}
    </div>
  ) : null;
}

export function AppShell({ sidebar, children }: { sidebar: ReactNode; children: ReactNode }) {
  return (
    <div className="sld-shell">
      {sidebar}
      <main className="sld-main">{children}</main>
    </div>
  );
}

export {
  Sidebar,
  SidebarAction,
  SidebarBrand,
  SidebarLink,
  SidebarSection,
  useSidebarCollapsed,
} from "./sidebar";
export { BrandSpinner } from "./brand";
export { ThemeProvider, ThemeToggle, THEME_STORAGE_KEY, useTheme, useThemeMode } from "./theme";
