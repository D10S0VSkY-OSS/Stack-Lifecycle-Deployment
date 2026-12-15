"use client";

import { ArrowDown } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import styles from "./stick-to-bottom.module.css";

/** How close to the end still counts as "at the bottom". */
export const NEAR_BOTTOM_PX = 40;

export type ScrollBox = {
  scrollTop: number;
  scrollHeight: number;
  clientHeight: number;
};

export function isNearBottom(box: ScrollBox, slack = NEAR_BOTTOM_PX): boolean {
  return box.scrollHeight - box.scrollTop - box.clientHeight <= slack;
}

/**
 * Pinned after a scroll event: reaching the end pins, moving up unpins, anything else
 * (a smooth jump on its way down) keeps the current state.
 */
export function pinnedAfterScroll(
  pinned: boolean,
  box: ScrollBox,
  previousTop: number,
): boolean {
  if (isNearBottom(box)) return true;
  return box.scrollTop < previousTop ? false : pinned;
}

const reducedMotion = () =>
  typeof matchMedia === "function" &&
  matchMedia("(prefers-reduced-motion: reduce)").matches;

/**
 * Keeps a scroll box pinned to its end while new content arrives, unless the reader
 * scrolled up. Content changes are observed, not rendered, so late growth also follows.
 */
export function useStickToBottom<T extends HTMLElement>() {
  const [box, setBox] = useState<T | null>(null);
  const [pinned, setPinnedState] = useState(true);
  const state = useRef({ pinned: true, top: 0 });
  const setPinned = useCallback((value: boolean) => {
    state.current.pinned = value;
    setPinnedState(value);
  }, []);
  useEffect(() => {
    if (!box) return;
    const follow = () => {
      if (state.current.pinned)
        box.scrollTo({ top: box.scrollHeight, behavior: "instant" });
    };
    const mutations = new MutationObserver(follow);
    mutations.observe(box, {
      childList: true,
      subtree: true,
      characterData: true,
    });
    const sizes = new ResizeObserver(follow);
    sizes.observe(box);
    for (const child of box.children) sizes.observe(child);
    follow();
    return () => (mutations.disconnect(), sizes.disconnect());
  }, [box]);
  const onScroll = useCallback(() => {
    if (!box) return;
    const next = pinnedAfterScroll(
      state.current.pinned,
      box,
      state.current.top,
    );
    state.current.top = box.scrollTop;
    if (next !== state.current.pinned) setPinned(next);
  }, [box, setPinned]);
  const jumpToBottom = useCallback(
    (smooth = true) => {
      setPinned(true);
      box?.scrollTo({
        top: box.scrollHeight,
        behavior: smooth && !reducedMotion() ? "smooth" : "instant",
      });
    },
    [box, setPinned],
  );
  return { ref: setBox, pinned, onScroll, jumpToBottom, setPinned };
}

/** Re-pins a box the reader scrolled away from; place it in a `position: relative` frame. */
export function JumpToBottom({
  visible,
  label,
  onClick,
}: {
  visible: boolean;
  label: string;
  onClick: () => void;
}) {
  if (!visible) return null;
  return (
    <button
      type="button"
      className={`sld-btn sld-btn-secondary sld-btn-sm ${styles.jump}`}
      onClick={onClick}
    >
      <ArrowDown aria-hidden size={14} />
      {label}
    </button>
  );
}
