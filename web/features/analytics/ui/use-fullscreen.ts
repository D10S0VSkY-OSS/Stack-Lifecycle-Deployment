"use client";

import { useEffect, useState, type RefObject } from "react";

/** Native fullscreen for one element; Escape leaves it as usual. */
export function useFullscreen(target: RefObject<HTMLElement | null>) {
  const [full, setFull] = useState(false);
  useEffect(() => {
    const sync = () => setFull(document.fullscreenElement === target.current);
    document.addEventListener("fullscreenchange", sync);
    return () => document.removeEventListener("fullscreenchange", sync);
  }, [target]);
  const toggle = () =>
    full ? void document.exitFullscreen() : void target.current?.requestFullscreen();
  return { full, toggle };
}
