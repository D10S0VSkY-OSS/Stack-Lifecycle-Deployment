"use client";

import { Plus, X } from "lucide-react";
import { useState, type KeyboardEvent } from "react";
import { Button, Input } from "./index";
import { IconButton } from "./icon-button";
import { Chip } from "./segmented";
import styles from "./collection-inputs.module.css";

/** Free-text list: Enter or comma adds, Backspace on empty removes the last one. */
export function TagInput({
  id,
  value,
  onChange,
  suggestions,
  placeholder,
  removeLabel,
  invalid,
}: {
  id?: string;
  value: string[];
  onChange: (next: string[]) => void;
  /** Offered through a native datalist; free text is still allowed. */
  suggestions?: string[];
  placeholder?: string;
  /** Accessible name of each remove button, `{tag}` is replaced. */
  removeLabel: string;
  invalid?: boolean;
}) {
  const [draft, setDraft] = useState("");
  const add = (text: string) => {
    const tag = text.trim();
    if (tag && !value.includes(tag)) onChange([...value, tag]);
    setDraft("");
  };
  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" || e.key === ",") {
      e.preventDefault();
      add(draft);
    }
    if (e.key === "Backspace" && !draft && value.length) onChange(value.slice(0, -1));
  };
  const listId = suggestions?.length && id ? `${id}-suggestions` : undefined;
  return (
    <div className={styles.tags}>
      {value.map((tag) => (
        <span className={styles.tag} key={tag}>
          {tag}
          <button
            aria-label={removeLabel.replace("{tag}", tag)}
            onClick={() => onChange(value.filter((t) => t !== tag))}
            type="button"
          >
            <X aria-hidden size={12} />
          </button>
        </span>
      ))}
      <input
        aria-invalid={invalid || undefined}
        className={styles.tagField}
        id={id}
        list={listId}
        onBlur={() => add(draft)}
        onChange={(e) => setDraft(e.target.value)}
        onKeyDown={onKeyDown}
        placeholder={placeholder}
        value={draft}
      />
      {listId ? (
        <datalist id={listId}>
          {suggestions?.filter((s) => !value.includes(s)).map((s) => <option key={s} value={s} />)}
        </datalist>
      ) : null}
    </div>
  );
}

/** Pick any of a fixed set of options; each one is a pressed toggle. */
export function MultiSelect({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: string[];
  value: string[];
  onChange: (next: string[]) => void;
}) {
  const toggle = (option: string, on: boolean) =>
    onChange(on ? [...value, option] : value.filter((v) => v !== option));
  return (
    <div aria-label={label} className={styles.chips} role="group">
      {options.map((option) => (
        <Chip key={option} onPressedChange={(on) => toggle(option, on)} pressed={value.includes(option)}>
          {option}
        </Chip>
      ))}
    </div>
  );
}

export type KeyValueLabels = { key: string; value: string; add: string; remove: string };

/** Edits a string map as rows; a key typed twice keeps the last value. */
export function KeyValueEditor({
  id,
  value,
  onChange,
  labels,
}: {
  id?: string;
  value: Record<string, string>;
  onChange: (next: Record<string, string>) => void;
  labels: KeyValueLabels;
}) {
  const rows = Object.entries(value);
  const write = (next: [string, string][]) => onChange(Object.fromEntries(next));
  const edit = (index: number, row: [string, string]) =>
    write(rows.map((r, i) => (i === index ? row : r)));
  return (
    <div className={styles.rows} id={id}>
      {rows.map(([k, v], index) => (
        <div className={styles.row} key={index}>
          <Input aria-label={labels.key} onChange={(e) => edit(index, [e.target.value, v])} value={k} />
          <Input aria-label={labels.value} onChange={(e) => edit(index, [k, e.target.value])} value={v} />
          <IconButton
            icon={<X aria-hidden size={14} />}
            label={`${labels.remove} ${k}`}
            onClick={() => write(rows.filter((_, i) => i !== index))}
          />
        </div>
      ))}
      <div>
        <Button
          onClick={() => write([...rows, [`key${rows.length + 1}`, ""]])}
          size="sm"
          type="button"
          variant="outline"
        >
          <Plus aria-hidden size={14} />
          {labels.add}
        </Button>
      </div>
    </div>
  );
}
