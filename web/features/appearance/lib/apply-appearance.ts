import type { Branding } from "./branding";
import { brandingCss } from "./branding-css";

export const BRANDING_STYLE_ID = "sld-branding";
/** Render cache for the inline init script: the preset and the stylesheet, nothing else. */
export const APPEARANCE_BOOT_KEY = "sld-appearance-boot";

export type AppearanceBoot = { flavor: string; css: string };

/**
 * Puts a branding on the page: the preset on `<html data-flavor>`, the customisation as a
 * stylesheet, and a `data-branding` stamp so charts and the mascot re-read their colours.
 */
export function applyAppearance(branding: Branding, doc: Document = document): AppearanceBoot {
  const root = doc.documentElement;
  const css = brandingCss(branding);
  root.dataset.flavor = branding.preset;
  let style = doc.getElementById(BRANDING_STYLE_ID);
  if (!style) {
    style = doc.createElement("style");
    style.id = BRANDING_STYLE_ID;
    doc.head.append(style);
  }
  if (style.textContent !== css) {
    style.textContent = css;
    root.dataset.branding = String(Date.now());
  }
  return { flavor: branding.preset, css };
}

/** Remembers what to paint before React loads; a full storage only costs a brief flash. */
export function rememberBoot(boot: AppearanceBoot, storage: Storage) {
  try {
    storage.setItem(APPEARANCE_BOOT_KEY, JSON.stringify(boot));
  } catch {
    // The branding itself is saved elsewhere; losing the cache is harmless.
  }
}
