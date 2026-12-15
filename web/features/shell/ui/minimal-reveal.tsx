"use client";

import { useEffect } from "react";
import { useMinimal } from "@/features/appearance/lib/use-painted-flavor";

/** What fades in: cards, tables and board columns of the page. */
const TARGETS = ".sld-main .sld-card, .sld-main .sld-table-wrap, .sld-main section";

/**
 * Minimal only, and only for people who allow motion: what starts below the fold fades
 * and rises in as it scrolls into view. Elements are hidden only by the attribute set
 * here, so without JS, or on any other preset, nothing is ever hidden.
 */
export function MinimalReveal() {
  const minimal = useMinimal();
  useEffect(() => {
    if (!minimal || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const seen = new IntersectionObserver((entries) => {
      for (const entry of entries.filter((e) => e.isIntersecting)) {
        (entry.target as HTMLElement).dataset.reveal = "in";
        seen.unobserve(entry.target);
      }
    });
    const mark = () => {
      for (const element of document.querySelectorAll<HTMLElement>(TARGETS)) {
        if (element.dataset.reveal) continue;
        const below = element.getBoundingClientRect().top > window.innerHeight;
        element.dataset.reveal = below ? "pending" : "in";
        if (below) seen.observe(element);
      }
    };
    mark();
    // Pages render their data late: newly added cards are marked as they appear.
    const added = new MutationObserver(mark);
    added.observe(document.body, { childList: true, subtree: true });
    return () => {
      added.disconnect();
      seen.disconnect();
      for (const element of document.querySelectorAll<HTMLElement>("[data-reveal]")) {
        delete element.dataset.reveal;
      }
    };
  }, [minimal]);
  return null;
}
