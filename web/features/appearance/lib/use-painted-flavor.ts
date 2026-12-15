"use client";

import { useSyncExternalStore } from "react";

function subscribe(onChange: () => void) {
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, { attributeFilter: ["data-flavor"] });
  return () => observer.disconnect();
}

const read = () => document.documentElement.dataset.flavor ?? null;

/**
 * The preset on screen (`<html data-flavor>`), drafts included: what behaviour tied to a
 * preset follows. Null on the server, so the first render matches the static markup.
 */
export function usePaintedFlavor(): string | null {
  return useSyncExternalStore(subscribe, read, () => null);
}

export const useMinimal = () => usePaintedFlavor() === "minimal";
