"use client";

import { useEffect, useRef, useState } from "react";

export const REVEAL_STEP = 50;

/** Infinite scroll for a list: shows `step` more rows each time the sentinel comes into
 *  view, then asks for the next page (`onEndReached`) once every loaded row shows. */
export function useReveal(total: number, more?: { hasMore?: boolean; onEndReached?: () => void }) {
  const [shown, setShown] = useState(REVEAL_STEP);
  const sentinel = useRef<HTMLDivElement | null>(null);
  const hasMore = Boolean(more?.hasMore);
  const onEnd = more?.onEndReached;
  useEffect(() => {
    const node = sentinel.current;
    if (!node || typeof IntersectionObserver === "undefined") return;
    const watcher = new IntersectionObserver(([entry]) => {
      if (!entry?.isIntersecting) return;
      if (shown < total) setShown((n) => n + REVEAL_STEP);
      else if (hasMore) onEnd?.();
    }, { rootMargin: "400px 0px" });
    watcher.observe(node);
    return () => watcher.disconnect();
  }, [shown, total, hasMore, onEnd]);
  // Without an observer (tests, very old browsers) every row shows.
  const limit = typeof IntersectionObserver === "undefined" ? total : shown;
  return { limit, sentinel, pending: shown < total || hasMore };
}
