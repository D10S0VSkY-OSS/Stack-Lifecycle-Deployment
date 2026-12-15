const OUTLINE = "3px solid var(--primary)";
const TRIES = 25;
const EVERY_MS = 200;
const SHOWN_MS = 4000;

/**
 * Points at a button marked `data-assistant-target` (the page may still be loading after
 * a navigation): scrolls it into view and outlines it for a few seconds. Never clicks it.
 */
export function highlightTarget(target: string, tries = TRIES): void {
  const element = document.querySelector<HTMLElement>(
    `[data-assistant-target="${target}"]`,
  );
  if (!element) {
    if (tries > 0)
      setTimeout(() => highlightTarget(target, tries - 1), EVERY_MS);
    return;
  }
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  element.scrollIntoView({
    block: "center",
    behavior: reduce ? "instant" : "smooth",
  });
  element.style.outline = OUTLINE;
  element.style.outlineOffset = "2px";
  setTimeout(() => {
    element.style.outline = "";
    element.style.outlineOffset = "";
  }, SHOWN_MS);
}
