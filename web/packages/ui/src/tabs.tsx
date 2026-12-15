"use client";

import { useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import styles from "./tabs.module.css";

export type TabItem = { id: string; label: string; content: ReactNode };

export type TabsProps = {
  label: string;
  items: TabItem[];
  defaultId?: string;
  /** Controlled mode: the parent owns the selected tab (e.g. to jump to one). */
  activeId?: string;
  onChange?: (id: string) => void;
};

const STEP: Record<string, number> = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 };

/** WAI-ARIA tabs with roving focus (arrow keys, Home, End). */
export function Tabs({ label, items, defaultId, activeId, onChange }: TabsProps) {
  const [active, setActive] = useActiveTab(defaultId ?? items[0]?.id, activeId, onChange);
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);
  const base = useId();

  const onKeyDown = (event: KeyboardEvent, index: number) => {
    const target = nextIndex(event.key, index, items.length);
    if (target === null) return;
    event.preventDefault();
    setActive(items[target]?.id);
    buttons.current[target]?.focus();
  };

  return (
    <div>
      <div role="tablist" aria-label={label} className={styles.list}>
        {items.map((item, index) => (
          <button
            key={item.id}
            ref={(node) => {
              buttons.current[index] = node;
            }}
            role="tab"
            id={`${base}-tab-${item.id}`}
            aria-selected={item.id === active}
            aria-controls={`${base}-panel-${item.id}`}
            tabIndex={item.id === active ? 0 : -1}
            className={styles.tab}
            onClick={() => setActive(item.id)}
            onKeyDown={(event) => onKeyDown(event, index)}
          >
            {item.label}
          </button>
        ))}
      </div>
      {items.map((item) => (
        <div
          key={item.id}
          role="tabpanel"
          id={`${base}-panel-${item.id}`}
          aria-labelledby={`${base}-tab-${item.id}`}
          hidden={item.id !== active}
          className={styles.panel}
        >
          {item.content}
        </div>
      ))}
    </div>
  );
}

export function nextIndex(key: string, index: number, count: number): number | null {
  if (key === "Home") return 0;
  if (key === "End") return count - 1;
  const step = STEP[key];
  return step === undefined ? null : (index + step + count) % count;
}

/** The selected tab: owned here unless the parent passes `activeId`. */
function useActiveTab(initial?: string, activeId?: string, onChange?: (id: string) => void) {
  const [own, setOwn] = useState(initial);
  const select = (id: string | undefined) => {
    if (id === undefined) return;
    setOwn(id);
    onChange?.(id);
  };
  return [activeId ?? own, select] as const;
}
