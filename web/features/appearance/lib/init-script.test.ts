// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from "vitest";
import { APPEARANCE_BOOT_KEY, applyAppearance, BRANDING_STYLE_ID } from "./apply-appearance";
import { appearanceInitScript } from "./init-script";

const run = () => new Function(appearanceInitScript())();
const root = () => document.documentElement;

beforeEach(() => {
  localStorage.clear();
  document.getElementById(BRANDING_STYLE_ID)?.remove();
  root().removeAttribute("data-flavor");
  root().removeAttribute("data-theme");
});

describe("appearanceInitScript", () => {
  it("paints the default preset in light mode when nothing is stored", () => {
    run();
    expect(root().dataset.theme).toBe("light");
    expect(root().dataset.flavor).toBe("minimal");
    expect(document.getElementById(BRANDING_STYLE_ID)).toBeNull();
  });

  it("restores the saved mode, preset and customisation before React", () => {
    localStorage.setItem("sld-theme", "dark");
    const boot = { flavor: "kiboup", css: "html[data-flavor][data-theme]{--brand-a:#F59E0B;}" };
    localStorage.setItem(APPEARANCE_BOOT_KEY, JSON.stringify(boot));
    run();
    expect(root().dataset.theme).toBe("dark");
    expect(root().dataset.flavor).toBe("kiboup");
    expect(document.getElementById(BRANDING_STYLE_ID)?.textContent).toBe(boot.css);
  });

  it("ignores an unknown preset and a broken cache", () => {
    localStorage.setItem(APPEARANCE_BOOT_KEY, JSON.stringify({ flavor: "x\"><script>" }));
    run();
    expect(root().dataset.flavor).toBe("minimal");
    localStorage.setItem(APPEARANCE_BOOT_KEY, "{");
    expect(run).not.toThrow();
  });
});

describe("applyAppearance", () => {
  it("sets the preset, writes the customisation and stamps the change", () => {
    const boot = applyAppearance({ preset: "corporate", accent: "#0EA5E9" });
    expect(root().dataset.flavor).toBe("corporate");
    expect(document.getElementById(BRANDING_STYLE_ID)?.textContent).toContain("--brand-a:#0EA5E9;");
    expect(root().dataset.branding).toBeTruthy();
    expect(boot.flavor).toBe("corporate");
  });

  it("switching presets keeps a single customisation stylesheet", () => {
    applyAppearance({ preset: "minimal", accent: "#0EA5E9" });
    applyAppearance({ preset: "volt" });
    expect(document.querySelectorAll(`#${BRANDING_STYLE_ID}`)).toHaveLength(1);
    expect(document.getElementById(BRANDING_STYLE_ID)?.textContent).toBe("");
  });
});
