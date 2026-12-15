import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { PRESET_SURFACES, THEME_PRESETS } from "./theme-presets";

const css = (preset: string) =>
  readFileSync(new URL(`./themes/${preset}.css`, import.meta.url), "utf8");

/** Custom properties declared in the block that follows `selector`. */
function block(source: string, selector: string): Map<string, string> {
  const start = source.indexOf(`${selector} {`);
  const body = source.slice(start, source.indexOf("\n}", start));
  const pairs = [...body.matchAll(/(--[\w-]+):\s*([^;]+);/g)].map((m) => [m[1]!, m[2]!.trim()]);
  return new Map(pairs as [string, string][]);
}

const PRESET_FILES = THEME_PRESETS.filter((preset) => preset !== "embudo");

describe.each(PRESET_FILES)("preset %s", (preset) => {
  const source = css(preset);
  const light = block(source, `[data-flavor="${preset}"]:not([data-theme="dark"])`);
  const dark = block(source, `[data-flavor="${preset}"][data-theme="dark"]`);

  it("sets the same tokens in light and dark, so no light colour leaks into dark", () => {
    expect(light.size).toBeGreaterThan(20);
    expect([...dark.keys()].sort()).toEqual([...light.keys()].sort());
  });

  it("matches the surfaces the contrast checks assume", () => {
    const surfaces = PRESET_SURFACES[preset];
    expect(light.get("--background")).toBe(surfaces.background);
    expect(light.get("--foreground")).toBe(surfaces.foreground);
    expect(light.get("--card")).toBe(surfaces.card);
  });
});
