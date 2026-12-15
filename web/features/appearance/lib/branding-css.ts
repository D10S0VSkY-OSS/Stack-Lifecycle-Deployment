import { AA_TEXT, blend, contrastRatio, readableInk } from "@sld/ui/contrast";
import { PRESET_SURFACES } from "@sld/ui/theme-presets";
import { BRAND_FONTS, type Branding } from "./branding";

export type BrandingIssue = "textContrast" | "sidebarContrast";

/** What blocks a save: unreadable text on the page or on the sidebar gradient (WCAG AA). */
export function brandingIssues(branding: Branding): BrandingIssue[] {
  const issues: BrandingIssue[] = [];
  const surfaces = PRESET_SURFACES[branding.preset];
  const text = branding.text ?? surfaces.foreground;
  const background = branding.background ?? surfaces.background;
  const worst = Math.min(contrastRatio(text, background), contrastRatio(text, surfaces.card));
  if ((branding.text || branding.background) && worst < AA_TEXT) issues.push("textContrast");
  if (sidebarStops(branding) && !sidebarInk(branding)) issues.push("sidebarContrast");
  return issues;
}

const sidebarStops = (b: Branding) =>
  b.sidebarTop && b.sidebarBottom ? [b.sidebarTop, b.sidebarBottom] : null;

/** The sidebar text colour picked for a custom gradient (auto-fixed to white or ink). */
export function sidebarInk(branding: Branding): string | null {
  const stops = sidebarStops(branding);
  return stops ? readableInk(stops) : null;
}

const MUTED_ALPHA = 0.74;

/** Secondary sidebar text (labels, email): softened ink, or full ink when softening would
 * drop it under AA on either stop. */
export function sidebarMuted(branding: Branding, ink: string): string {
  const stops = [branding.sidebarTop!, branding.sidebarBottom!];
  const readable = stops.every((s) => contrastRatio(blend(ink, s, MUTED_ALPHA), s) >= AA_TEXT);
  return readable ? `color-mix(in srgb, ${ink} ${MUTED_ALPHA * 100}%, transparent)` : ink;
}

const declarations = (vars: Record<string, string | undefined>) =>
  Object.entries(vars)
    .filter(([, value]) => value)
    .map(([name, value]) => `${name}:${value};`)
    .join("");

/** Applies in both modes: accent, typography and the sidebar gradient. */
function anyModeVars(b: Branding): Record<string, string | undefined> {
  const ink = sidebarInk(b);
  const font = b.font ? BRAND_FONTS[b.font] : undefined;
  const mix = (pct: number) => (ink ? `color-mix(in srgb, ${ink} ${pct}%, transparent)` : undefined);
  return {
    "--brand-a": b.accent,
    "--sidebar-marker": b.accent,
    "--font-display": font,
    "--font-sidebar": font,
    "--sidebar-bg": ink ? `linear-gradient(180deg, ${b.sidebarTop} 0%, ${b.sidebarBottom} 100%)` : undefined,
    "--sidebar-fg": ink ?? undefined,
    "--sidebar-muted": ink ? sidebarMuted(b, ink) : undefined,
    "--sidebar-hover": mix(8),
    "--sidebar-active": mix(15),
    "--sidebar-border": mix(14),
    "--sidebar-surface": ink ? b.sidebarBottom : undefined,
  };
}

/** Light mode only: in dark the preset keeps its surfaces, or the page would glare. */
function lightModeVars(b: Branding): Record<string, string | undefined> {
  return {
    "--primary": b.primary,
    "--primary-foreground": b.primary ? (readableInk([b.primary]) ?? "#FFFFFF") : undefined,
    "--brand-b": b.primary,
    "--background": b.background,
    "--foreground": b.text,
  };
}

/**
 * The stylesheet that lays the customisation over the preset. `html[data-flavor]…` outranks
 * the preset rules (0,2,0) without `!important`, and never reaches a settings preview card.
 * Only validated hex values and fixed font stacks are interpolated.
 */
export function brandingCss(branding: Branding): string {
  const any = declarations(anyModeVars(branding));
  const light = declarations(lightModeVars(branding));
  return [
    any && `html[data-flavor][data-theme]{${any}}`,
    light && `html[data-flavor]:not([data-theme="dark"]){${light}}`,
  ]
    .filter(Boolean)
    .join("\n");
}
