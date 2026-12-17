"use client";

import { Check, ChevronDown, X } from "lucide-react";
import { useState, type KeyboardEvent } from "react";
import { nextIndex } from "@sld/ui/listbox";
import { useProjects } from "@/features/onboarding/lib/api";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import styles from "./project-picker.module.css";

export const ALL = "*";

/** "All" stands alone: picking it drops the rest, picking a project drops it. */
export function toggled(value: string[], slug: string): string[] {
  if (value.includes(slug)) return value.filter((v) => v !== slug);
  return slug === ALL ? [ALL] : [...value.filter((v) => v !== ALL), slug];
}

/** Projects as removable tags over a searchable list that stays open while picking.
 *  Values are project slugs (`by="squad"`: the name users keep), or ["*"] for every one. */
export function ProjectPicker({ id, value: given, onChange, by = "slug" }: {
  id: string;
  value: string[];
  by?: "slug" | "squad";
  onChange: (next: string[]) => void;
}) {
  const t = useTranslations("projectTerm.picker");
  const projects = useProjects(useWorkspaces().current?.slug).data ?? [];
  const [open, setOpen] = useState(false);
  const [typed, setTyped] = useState("");
  const [active, setActive] = useState(0);
  const names = new Map(projects.map((p) => [p[by], p.name]));
  // Either name of a project is the same tag; one that is no longer listed stays as it is.
  const known = new Map(projects.flatMap((p) => [[p.slug, p[by]], [p.squad, p[by]]]));
  const value = [...new Set(given.map((v) => known.get(v) ?? v))];
  const label = (slug: string) => (slug === ALL ? t("all") : (names.get(slug) ?? slug));
  const needle = typed.trim().toLowerCase();
  const shown = [ALL, ...names.keys()].filter((slug) => `${slug} ${label(slug)}`.toLowerCase().includes(needle));
  const listId = `${id}-list`;

  const pick = (slug: string | undefined) => {
    if (!slug) return;
    onChange(toggled(value, slug));
    setTyped("");
  };
  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    const moved = e.key === "ArrowDown" || e.key === "ArrowUp" ? nextIndex(e.key, active, shown.length) : null;
    if (moved !== null) {
      e.preventDefault();
      setActive(open ? moved : 0);
      setOpen(true);
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (open) pick(shown[active]);
      else setOpen(true);
    } else if (e.key === "Escape") setOpen(false);
    else if (e.key === "Backspace" && !typed && value.length) onChange(value.slice(0, -1));
  };

  return (
    <div className={styles.root}>
      <div className={styles.box}>
        {value.map((slug) => (
          <span className={styles.tag} key={slug}>
            {label(slug)}
            <button aria-label={t("remove", { name: label(slug) })} onClick={() => onChange(value.filter((v) => v !== slug))} type="button">
              <X aria-hidden size={12} />
            </button>
          </span>
        ))}
        <input
          aria-activedescendant={open && shown[active] ? `${listId}-${active}` : undefined}
          aria-autocomplete="list"
          aria-controls={listId}
          aria-expanded={open}
          autoComplete="off"
          className={styles.field}
          id={id}
          onBlur={() => {
            setOpen(false);
            setTyped("");
          }}
          onChange={(e) => {
            setTyped(e.target.value);
            setActive(0);
            setOpen(true);
          }}
          onClick={() => setOpen(true)}
          onKeyDown={onKeyDown}
          placeholder={value.length ? "" : t("choose")}
          role="combobox"
          value={typed}
        />
        <ChevronDown aria-hidden className={styles.chevron} size={16} />
      </div>
      <ul aria-multiselectable className={styles.list} hidden={!open} id={listId} role="listbox">
        {shown.map((slug, index) => (
          <li
            aria-selected={value.includes(slug)}
            className={styles.option}
            data-active={index === active || undefined}
            id={`${listId}-${index}`}
            key={slug}
            // mousedown, not click: the input's blur would close the list first.
            onMouseDown={(e) => {
              e.preventDefault();
              pick(slug);
            }}
            role="option"
          >
            <span className={styles.check}>{value.includes(slug) ? <Check aria-hidden size={14} /> : null}</span>
            {label(slug)}
          </li>
        ))}
        {shown.length ? null : <li className={styles.none} role="presentation">{t("none")}</li>}
      </ul>
    </div>
  );
}
