/** One colour per chart (`options.color`): a hex, or a theme token read from CSS so it
 * follows light, dark and every theme. Mirrors ChartOptions.color in the API's dto.py. */
export const THEME_COLORS = [
  "primary", "accent", "success", "warning", "danger",
  "chart-1", "chart-2", "chart-3", "chart-4", "chart-5", "chart-6", "chart-7", "chart-8",
] as const; // prettier-ignore

const HEX = /^#[0-9a-f]{6}$/i;

export function isChartColor(value: unknown): value is string {
  return typeof value === "string" && (HEX.test(value) || THEME_COLORS.some((t) => t === value));
}

/** For CSS: a token becomes its custom property. */
export const cssColor = (color: string) => (HEX.test(color) ? color : `var(--${color})`);

/** For canvas charts: a token resolved now, through `read` (cssVar). */
export const resolvedColor = (color: string, read: (name: string) => string) =>
  HEX.test(color) ? color : read(`--${color}`).trim() || color;

/** The chart's own colour first, the palette after it without a repeat. */
export function withColorFirst(color: string | undefined, palette: string[]): string[] {
  if (!color) return palette;
  return [color, ...palette.filter((entry) => entry.toLowerCase() !== color.toLowerCase())];
}
