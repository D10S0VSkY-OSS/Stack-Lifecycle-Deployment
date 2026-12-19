"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import { useTranslations } from "@/lib/i18n-client";
import { useSearchShortcut } from "../lib/search-shortcut";
import { SEARCH_KINDS, searchResults, type SearchKind } from "../lib/search-results";
import { useSearchSources } from "../lib/use-search-sources";
import type { NavItem } from "./breadcrumb";
import styles from "./search-overlay.module.css";

/** The kind chips: plain words, the chosen one underlined. */
function KindChips({ kind, onPick }: { kind: SearchKind; onPick: (kind: SearchKind) => void }) {
  const t = useTranslations("shell.searchOverlay");
  return (
    <div aria-label={t("filters")} className={styles.chips} role="group">
      {SEARCH_KINDS.map((option) => (
        <button
          aria-pressed={kind === option}
          className={styles.chip}
          key={option}
          onClick={() => onPick(option)}
          type="button"
        >
          {t(`kinds.${option}`)}
        </button>
      ))}
    </div>
  );
}

/** Kinds whose Enter opens the filtered deployments board; the rest open the top match. */
const BOARD_KINDS: readonly SearchKind[] = ["all", "deployment"];

/** Full-screen search: type and the matches list below; Enter opens the board or top match. */
function SearchOverlay({ nav, onClose }: { nav: readonly NavItem[]; onClose: () => void }) {
  const t = useTranslations("shell.searchOverlay");
  const router = useRouter();
  const dialog = useRef<HTMLDialogElement>(null);
  const inputId = useId();
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState<SearchKind>("all");
  const results = searchResults(useSearchSources(nav), query, kind);
  useEffect(() => dialog.current?.showModal?.(), []);
  const close = () => dialog.current?.close();
  return (
    <dialog aria-label={t("title")} className={styles.overlay} onClose={onClose} ref={dialog}>
      <div className={styles.head}>
        <form
          className={styles.form}
          onSubmit={(event) => {
            event.preventDefault();
            const top = BOARD_KINDS.includes(kind) ? undefined : results[0]?.href;
            close();
            router.push(top ?? `/deploys?q=${encodeURIComponent(query)}`);
          }}
          role="search"
        >
          <label className={styles.label} htmlFor={inputId}>
            {t("label")}
          </label>
          <input
            autoComplete="off"
            autoFocus
            className={styles.input}
            id={inputId}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={t("placeholder")}
            type="search"
            value={query}
          />
        </form>
        <button className={styles.close} onClick={close} type="button">
          {t("close")}
        </button>
      </div>
      <KindChips kind={kind} onPick={setKind} />
      <p aria-live="polite" className={styles.count}>
        {t("count", { count: results.length })}
      </p>
      <ul className={styles.results}>
        {results.slice(0, 60).map((result) => (
          <li key={result.key}>
            <Link className={styles.result} href={result.href} onClick={close}>
              <span className={styles.kind}>{t(`kinds.${result.kind}`)}</span>
              <span className={styles.name}>{result.title}</span>
              <span className={styles.meta}>{result.meta}</span>
            </Link>
          </li>
        ))}
      </ul>
    </dialog>
  );
}

/** Minimal's search: a word in the top bar that opens the full-screen overlay. */
export function MinimalSearch({ nav }: { nav: readonly NavItem[] }) {
  const t = useTranslations("shell.searchOverlay");
  const [open, setOpen] = useState(false);
  useSearchShortcut(useCallback(() => setOpen(true), []));
  return (
    <>
      <button aria-haspopup="dialog" aria-keyshortcuts="Control+K Meta+K" className={styles.trigger} onClick={() => setOpen(true)} type="button">
        {t("open")}
      </button>
      {open ? <SearchOverlay nav={nav} onClose={() => setOpen(false)} /> : null}
    </>
  );
}
