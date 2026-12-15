"use client";

import { useState, type KeyboardEvent, type ReactNode } from "react";
import styles from "./listbox.module.css";

export type ListboxOption = { value: string; label: string; icon?: ReactNode; hint?: ReactNode };

/** Index after a key press in an open list of `count` options; null = key not handled. */
export function nextIndex(key: string, current: number, count: number): number | null {
  const moves: Record<string, number> = {
    ArrowDown: Math.min(current + 1, count - 1),
    ArrowUp: Math.max(current - 1, 0),
    Home: 0,
    End: count - 1,
  };
  return key in moves ? moves[key] : null;
}

/** First option after `from` whose label starts with `letter` (type-ahead), else `from`. */
export function typeAhead(options: ListboxOption[], letter: string, from: number): number {
  const order = [...options.slice(from + 1), ...options.slice(0, from + 1)];
  const hit = order.find((o) => o.label.toLowerCase().startsWith(letter.toLowerCase()));
  return hit ? options.indexOf(hit) : from;
}

/** Select-only combobox (WAI-ARIA 1.2): like a `<select>`, but options carry an icon.
 *  `id` goes on the button, so `<Label htmlFor={id}>` names it; without a visible
 *  label, `label` names it. `className` adds to the button (e.g. sld-select-inline). */
export function Listbox({
  id,
  value,
  options,
  onChange,
  invalid,
  label,
  className,
}: {
  id: string;
  value: string;
  options: ListboxOption[];
  onChange: (value: string) => void;
  invalid?: boolean;
  label?: string;
  className?: string;
}) {
  const listId = `${id}-list`;
  const selected = Math.max(0, options.findIndex((o) => o.value === value));
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(selected);
  const show = () => {
    setActive(selected);
    setOpen(true);
  };
  const pick = (index: number) => {
    if (options[index]) onChange(options[index].value);
    setOpen(false);
  };
  const onKeyDown = (e: KeyboardEvent<HTMLButtonElement>) => {
    const moved = nextIndex(e.key, active, options.length);
    const handlers: Record<string, () => void> = {
      Enter: () => (open ? pick(active) : show()),
      " ": () => (open ? pick(active) : show()),
      Escape: () => setOpen(false),
      Tab: () => open && pick(active),
    };
    if (moved !== null) {
      e.preventDefault();
      if (open) setActive(moved);
      else show();
    } else if (e.key in handlers) {
      if (e.key !== "Tab") e.preventDefault();
      handlers[e.key]();
    } else if (e.key.length === 1) {
      setActive(typeAhead(options, e.key, active));
    }
  };
  const current = options[selected];
  const optionId = (index: number) => `${listId}-${index}`;
  return (
    <div className={styles.root}>
      <button
        aria-activedescendant={open ? optionId(active) : undefined}
        aria-controls={listId}
        aria-expanded={open}
        aria-haspopup="listbox"
        aria-invalid={invalid || undefined}
        aria-label={label}
        className={`sld-input sld-select ${styles.trigger} ${className ?? ""}`}
        id={id}
        onBlur={() => setOpen(false)}
        onClick={() => (open ? setOpen(false) : show())}
        onKeyDown={onKeyDown}
        role="combobox"
        type="button"
      >
        {current?.icon}
        <span className={styles.label}>{current?.label}</span>
        {current?.hint}
      </button>
      <ul className={styles.list} hidden={!open} id={listId} role="listbox">
        {options.map((option, index) => (
          <li
            aria-selected={index === selected}
            className={styles.option}
            data-active={index === active || undefined}
            id={optionId(index)}
            key={option.value}
            // mousedown, not click: the button's blur would close the list first.
            onMouseDown={(e) => {
              e.preventDefault();
              pick(index);
            }}
            role="option"
          >
            {option.icon}
            <span className={styles.label}>{option.label}</span>
            {option.hint}
          </li>
        ))}
      </ul>
    </div>
  );
}
