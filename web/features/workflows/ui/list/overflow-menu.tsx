"use client";

import { MoreHorizontal } from "lucide-react";
import { useRef, type FocusEvent, type KeyboardEvent, type ReactNode } from "react";
import styles from "./menu.module.css";

export type MenuItem = {
  label: string;
  icon: ReactNode;
  onSelect: () => void;
  danger?: boolean;
  disabled?: boolean;
  /** Draw a line above this item. */
  separated?: boolean;
};

/** A `<details>` menu (as in the top bar): closes on pick, Escape or focus leaving it. */
export function OverflowMenu({ label, items }: { label: string; items: MenuItem[] }) {
  const ref = useRef<HTMLDetailsElement>(null);
  const close = () => ref.current?.removeAttribute("open");
  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key !== "Escape" || !ref.current?.open) return;
    close();
    ref.current.querySelector("summary")?.focus();
  };
  const onBlur = (event: FocusEvent) => {
    if (!ref.current?.contains(event.relatedTarget as Node | null)) close();
  };
  return (
    <details className={styles.menu} onBlur={onBlur} onKeyDown={onKeyDown} ref={ref}>
      <summary aria-label={label} className={styles.trigger} title={label}>
        <MoreHorizontal aria-hidden size={18} />
      </summary>
      <div className={styles.items}>
        {items.map((item) => (
          <MenuButton item={item} key={item.label} onPicked={close} />
        ))}
      </div>
    </details>
  );
}

function MenuButton({ item, onPicked }: { item: MenuItem; onPicked: () => void }) {
  return (
    <>
      {item.separated ? <span aria-hidden className={styles.separator} /> : null}
      <button
        className={styles.item}
        data-danger={item.danger ?? false}
        disabled={item.disabled}
        onClick={() => {
          onPicked();
          item.onSelect();
        }}
        type="button"
      >
        {item.icon}
        {item.label}
      </button>
    </>
  );
}
