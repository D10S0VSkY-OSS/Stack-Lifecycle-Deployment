/**
 * WCAG 2.x contrast between two `#rrggbb` colours. Pure: the appearance settings use it to
 * refuse unreadable text and to pick a readable ink for custom surfaces.
 */
export const AA_TEXT = 4.5;

const LIGHT_INK = "#FFFFFF";
const DARK_INK = "#111827";

function channel(value: number): number {
  const s = value / 255;
  return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
}

/** Relative luminance of a `#rrggbb` colour (0 black … 1 white). */
export function luminance(hex: string): number {
  const n = Number.parseInt(hex.replace("#", ""), 16);
  const [r, g, b] = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map(channel);
  return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!;
}

export function contrastRatio(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi! + 0.05) / (lo! + 0.05);
}

/** Lowest contrast of `ink` against every background (a gradient's stops). */
export const worstContrast = (ink: string, backgrounds: readonly string[]) =>
  Math.min(...backgrounds.map((bg) => contrastRatio(ink, bg)));

/**
 * White or near-black, whichever reads on every background at AA; `null` when neither does
 * (a gradient from very light to very dark).
 */
export function readableInk(backgrounds: readonly string[]): string | null {
  const best = [LIGHT_INK, DARK_INK].sort(
    (a, b) => worstContrast(b, backgrounds) - worstContrast(a, backgrounds),
  )[0]!;
  return worstContrast(best, backgrounds) >= AA_TEXT ? best : null;
}

/** `ink` laid at `alpha` (0…1) over `background`, as `#RRGGBB` (what a translucent text shows). */
export function blend(ink: string, background: string, alpha: number): string {
  const rgb = (hex: string) => [16, 8, 0].map((s) => (Number.parseInt(hex.slice(1), 16) >> s) & 255);
  const [a, b] = [rgb(ink), rgb(background)];
  const mixed = a.map((c, i) => Math.round(c * alpha + b[i]! * (1 - alpha)));
  return `#${mixed.map((c) => c.toString(16).padStart(2, "0")).join("").toUpperCase()}`;
}
