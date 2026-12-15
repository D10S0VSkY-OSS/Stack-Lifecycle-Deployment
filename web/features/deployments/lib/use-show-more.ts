import { useCallback, useEffect, useState } from "react";

/** Cards a board column adds each time its end scrolls into view. */
export const COLUMN_PAGE = 5;

/**
 * How many of `total` items to show, growing by `step` when the sentinel element
 * nears the bottom of its scrolling `root`. `more` is the same step for a button.
 */
export function useShowMore(total: number, step = COLUMN_PAGE) {
  const [shown, setShown] = useState(step);
  const [root, setRoot] = useState<HTMLElement | null>(null);
  const [sentinel, setSentinel] = useState<HTMLElement | null>(null);
  const more = useCallback(() => setShown((n) => n + step), [step]);
  const visible = Math.min(shown, total);

  // Re-observed after every step: a sentinel still in view fires again and the
  // column keeps filling until it overflows.
  useEffect(() => {
    if (!sentinel || typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) more();
      },
      { root, rootMargin: "0px 0px 120px 0px" },
    );
    observer.observe(sentinel);
    return () => observer.disconnect();
  }, [root, sentinel, more, visible]);

  return { visible, hasMore: visible < total, more, rootRef: setRoot, sentinelRef: setSentinel };
}
