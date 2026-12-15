"use client";

import { Button } from "@sld/ui";
import { Dialog } from "@sld/ui/dialog";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState, type ReactNode } from "react";
import { useTranslations } from "@/lib/i18n-client";
import type { useBoardFilters } from "./use-board-filters";
import styles from "./filter-panel.module.css";

/** The URL keys the panel's controls write; search words and the provider tab stay. */
const PANEL_KEYS = ["env", "squad", "engine", "status", "drift", "approval"] as const;

type Props = { shown: number; state: ReturnType<typeof useBoardFilters>; children: ReactNode };

/** Minimal's filters: a word with the active count, and the controls in a side panel. */
export function FilterPanel({ shown, state, children }: Props) {
  const t = useTranslations("deployments.filterPanel");
  const common = useTranslations("common");
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const [open, setOpen] = useState(false);
  const active = PANEL_KEYS.filter((key) => state.filters[key]).length;
  // One URL change for all of them: a `set` per key would race on the same params.
  const clear = () => {
    const next = new URLSearchParams(params);
    PANEL_KEYS.forEach((key) => next.delete(key));
    router.replace(`${pathname}?${next}`, { scroll: false });
  };
  return (
    <>
      <button aria-haspopup="dialog" className={styles.trigger} onClick={() => setOpen(true)} type="button">
        {t("open", { count: active })}
      </button>
      <Dialog
        className={styles.panel}
        closeLabel={common("close")}
        onClose={() => setOpen(false)}
        open={open}
        size="side"
        title={t("title")}
      >
        <p aria-live="polite" className={styles.count}>
          {t("count", { count: shown })}
        </p>
        <div className={styles.controls}>{children}</div>
        <div className={styles.actions}>
          <Button onClick={() => setOpen(false)} type="button">
            {t("show", { count: shown })}
          </Button>
          <Button disabled={active === 0} onClick={clear} type="button" variant="ghost">
            {t("clear")}
          </Button>
        </div>
      </Dialog>
    </>
  );
}
