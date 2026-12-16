/**
 * The selectable looks. Each one is a CSS file in `themes/` scoped by `data-flavor` on
 * `<html>` (or on any element, which is how the settings cards preview them). Pure module:
 * the server layout and the inline init script import it too.
 */
/** Where the person's light/dark choice lives (ThemeProvider and the inline init script). */
export const THEME_STORAGE_KEY = "sld-theme";

export const THEME_PRESETS = ["volt", "kiboup", "minimal", "corporate", "embudo"] as const;
export type ThemePreset = (typeof THEME_PRESETS)[number];
export const DEFAULT_PRESET: ThemePreset = "minimal";

export const isThemePreset = (value: unknown): value is ThemePreset =>
  THEME_PRESETS.includes(value as ThemePreset);

/**
 * Light-mode surfaces of each preset, for contrast checks of custom colours. They mirror
 * the CSS files (a test keeps them in step).
 */
export const PRESET_SURFACES: Record<
  ThemePreset,
  { background: string; foreground: string; card: string }
> = {
  volt: { background: "#F5F8FB", foreground: "#262B40", card: "#FFFFFF" },
  kiboup: { background: "#F8F9FA", foreground: "#111111", card: "#FFFFFF" },
  minimal: { background: "#FFFFFF", foreground: "#000000", card: "#FFFFFF" },
  corporate: { background: "#F5F2EA", foreground: "#1F2A24", card: "#FFFDF8" },
  embudo: { background: "#F6F7F9", foreground: "#14161B", card: "#FFFFFF" },
};
