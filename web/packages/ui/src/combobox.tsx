"use client";

import { useState, type KeyboardEvent, type ReactNode } from "react";
import { nextIndex } from "./listbox";
import styles from "./listbox.module.css";

export type ComboboxOption = { value: string; label?: string; hint?: ReactNode; icon?: ReactNode; group?: string };

/** Options to show: all of them until the user types, then those whose value or
 *  label contains the typed text. */
export function visibleOptions(options: ComboboxOption[], typed: string | null): ComboboxOption[] {
  const needle = (typed ?? "").trim().toLowerCase();
  if (!needle) return options;
  return options.filter((o) => `${o.value} ${o.label ?? ""}`.toLowerCase().includes(needle));
}

/** Options grouped in first-seen order; ungrouped ones under "". */
export function groupsOf(options: ComboboxOption[]): [string, ComboboxOption[]][] {
  const groups = new Map<string, ComboboxOption[]>();
  for (const option of options) groups.set(option.group ?? "", [...(groups.get(option.group ?? "") ?? []), option]);
  return [...groups];
}

/** Editable combobox (WAI-ARIA 1.2, list autocomplete): free text, plus suggestions
 *  that may be grouped and carry a hint. `id` goes on the input for `<Label htmlFor>`. */
export function Combobox({
  id,
  value,
  options,
  onChange,
  invalid,
  placeholder,
  describedBy,
}: {
  id: string;
  value: string;
  options: ComboboxOption[];
  onChange: (value: string) => void;
  invalid?: boolean;
  placeholder?: string;
  describedBy?: string;
}) {
  const listId = `${id}-list`;
  const [open, setOpen] = useState(false);
  const [typed, setTyped] = useState<string | null>(null); // null: not typing
  const [active, setActive] = useState(-1);
  const shown = visibleOptions(options, typed);
  const close = () => {
    setOpen(false);
    setTyped(null);
  };
  const pick = (option: ComboboxOption | undefined) => {
    if (option) onChange(option.value);
    close();
  };
  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    const moved = e.key === "ArrowDown" || e.key === "ArrowUp" ? nextIndex(e.key, active, shown.length) : null;
    if (moved !== null) {
      e.preventDefault();
      setActive(open ? moved : Math.max(0, shown.findIndex((o) => o.value === value)));
      setOpen(true);
    } else if (open && (e.key === "Enter" || e.key === "Escape")) {
      e.preventDefault();
      pick(e.key === "Enter" ? shown[active] : undefined);
    }
  };
  const optionId = (index: number) => `${listId}-${index}`;
  const expanded = open && shown.length > 0;
  return (
    <div className={styles.root}>
      <input
        aria-activedescendant={expanded && shown[active] ? optionId(active) : undefined}
        aria-autocomplete="list"
        aria-controls={listId}
        aria-describedby={describedBy}
        aria-expanded={expanded}
        aria-invalid={invalid || undefined}
        autoComplete="off"
        className="sld-input"
        id={id}
        onBlur={close}
        onChange={(e) => {
          setTyped(e.target.value);
          setOpen(true);
          setActive(-1);
          onChange(e.target.value);
        }}
        onClick={() => setOpen((o) => !o)}
        onKeyDown={onKeyDown}
        placeholder={placeholder}
        role="combobox"
        value={value}
      />
      <ul className={styles.list} hidden={!expanded} id={listId} role="listbox">
        {groupsOf(shown).map(([group, members]) => (
          <li aria-label={group || undefined} key={group} role={group ? "group" : "none"}>
            {group ? <div aria-hidden className={styles.group}>{group}</div> : null}
            <ul className={styles.groupList} role="none">
              {members.map((option) => {
                const index = shown.indexOf(option);
                return (
                  <li
                    aria-selected={option.value === value}
                    className={styles.option}
                    data-active={index === active || undefined}
                    id={optionId(index)}
                    key={option.value}
                    // mousedown, not click: the input's blur would close the list first.
                    onMouseDown={(e) => {
                      e.preventDefault();
                      pick(option);
                    }}
                    role="option"
                  >
                    {option.icon}
                    <span className={styles.label}>{option.label ?? option.value}</span>
                    {option.hint ? <span className={styles.hint}>{option.hint}</span> : null}
                  </li>
                );
              })}
            </ul>
          </li>
        ))}
      </ul>
    </div>
  );
}
