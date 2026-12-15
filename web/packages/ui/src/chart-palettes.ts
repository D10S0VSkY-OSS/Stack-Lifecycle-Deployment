/**
 * Chart palettes. `brand` follows the brand (lime, violet, teal…) and lives in CSS
 * (`--chart-1..8`, light and dark steps in a CVD-safe order, checked with the data-viz
 * palette validator against the card surfaces #f5f6f7 and #1b2023). The themed ones
 * mirror the suite's dashboards (same names and hues), with a light and a dark set.
 * The single-hue ramps are for one series or ordered data, the same in both modes.
 */
export const CATEGORICAL_SLOTS = 8;

const THEMED = {
  vivid: {
    light: ["#0072b2", "#e69f00", "#009e73", "#d55e00", "#cc79a7", "#56b4e9", "#b59f00", "#4b5563"],
    dark: ["#3ea8f0", "#ffb627", "#2fd4a3", "#ff7a33", "#e89ac7", "#8fd0f5", "#f0e442", "#d1d5db"],
  },
  ocean: {
    light: ["#1d4ed8", "#0891b2", "#0d9488", "#4f46e5", "#0284c7", "#059669", "#6366f1", "#155e75"],
    dark: ["#60a5fa", "#22d3ee", "#2dd4bf", "#818cf8", "#38bdf8", "#34d399", "#a5b4fc", "#67e8f9"],
  },
  sunset: {
    light: ["#c2410c", "#e11d48", "#d97706", "#be185d", "#ea580c", "#9f1239", "#ca8a04", "#7c2d12"],
    dark: ["#fb923c", "#fb7185", "#fbbf24", "#f472b6", "#fdba74", "#fda4af", "#facc15", "#f97316"],
  },
  forest: {
    light: ["#15803d", "#4d7c0f", "#0f766e", "#a16207", "#166534", "#65a30d", "#78350f", "#047857"],
    dark: ["#4ade80", "#a3e635", "#2dd4bf", "#facc15", "#86efac", "#bef264", "#d6a35c", "#34d399"],
  },
  berry: {
    light: ["#7e22ce", "#be123c", "#a21caf", "#4338ca", "#db2777", "#6d28d9", "#9d174d", "#c026d3"],
    dark: ["#c084fc", "#fb7185", "#e879f9", "#a5b4fc", "#f472b6", "#a78bfa", "#f9a8d4", "#f0abfc"],
  },
  pastel: {
    light: ["#7aa6db", "#f2a07b", "#7fc8a9", "#c9a0dc", "#f4c26b", "#f28fad", "#8fd3e0", "#b5b9c4"],
    dark: ["#a8c8f0", "#f8c0a4", "#a8e0c5", "#ddc2ec", "#f8d898", "#f6b5c9", "#b5e6ee", "#d0d4dc"],
  },
  mono: {
    light: ["#0f172a", "#1e3a5f", "#334155", "#3b5b7f", "#64748b", "#6b8cae", "#94a3b8", "#a3b4c8"],
    dark: ["#f1f5f9", "#c7d7ea", "#cbd5e1", "#9db8d6", "#94a3b8", "#7393b5", "#64748b", "#4f6987"],
  },
} as const;

export const RAMPS = {
  blue: ["#6da7ec", "#3987e5", "#256abf", "#184f95"],
  orange: ["#eb9c7f", "#df7249", "#c94908", "#9d3806"],
  aqua: ["#62b890", "#129f6e", "#107e57", "#0b6041"],
  violet: ["#a8a8fb", "#8a84f6", "#6f5fe7", "#5547b9"],
} as const;

type Themed = keyof typeof THEMED;
type Ramp = keyof typeof RAMPS;

export const PALETTE_NAMES = [
  "brand",
  ...(Object.keys(THEMED) as Themed[]),
  ...(Object.keys(RAMPS) as Ramp[]),
] as const;
export type PaletteName = (typeof PALETTE_NAMES)[number];

type ReadVar = (name: string) => string;

/**
 * Colours of a palette for the current theme; `read` returns a CSS custom property and
 * `dark` picks the dark set of a themed palette. An unknown name falls back to `brand`.
 */
export function paletteColors(name: PaletteName, read: ReadVar, dark = false): string[] {
  if (name in THEMED) return [...THEMED[name as Themed][dark ? "dark" : "light"]];
  if (name in RAMPS) return [...RAMPS[name as Ramp]];
  return Array.from({ length: CATEGORICAL_SLOTS }, (_, i) => read(`--chart-${i + 1}`).trim());
}

/**
 * Colour of each series: a fixed choice wins, the rest take slots by the series' first
 * appearance, so a filter that drops a series never repaints the others.
 */
export function seriesColors(
  series: string[],
  palette: string[],
  fixed: Record<string, string> = {},
): Record<string, string> {
  const taken = new Set(Object.values(fixed));
  const free = palette.filter((colour) => !taken.has(colour));
  const pool = free.length ? free : palette;
  let next = 0;
  return Object.fromEntries(
    series.map((name) => [name, fixed[name] ?? pool[next++ % pool.length] ?? ""]),
  );
}
