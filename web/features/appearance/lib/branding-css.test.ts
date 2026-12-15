import { describe, expect, it } from "vitest";
import { brandingCss, brandingIssues, sidebarInk, sidebarMuted } from "./branding-css";

describe("brandingIssues (WCAG AA)", () => {
  it("accepts the preset untouched and readable custom colours", () => {
    expect(brandingIssues({ preset: "volt" })).toEqual([]);
    expect(brandingIssues({ preset: "volt", text: "#111111", background: "#F8F9FA" })).toEqual([]);
  });

  it("refuses text that does not read on the background", () => {
    expect(brandingIssues({ preset: "volt", text: "#9CA3AF" })).toEqual(["textContrast"]);
    expect(brandingIssues({ preset: "minimal", background: "#000000" })).toEqual(["textContrast"]);
  });

  it("refuses a sidebar gradient no ink can read on, and auto-fixes the others", () => {
    expect(brandingIssues({ preset: "volt", sidebarTop: "#FFFFFF", sidebarBottom: "#000000" })).toEqual([
      "sidebarContrast",
    ]);
    expect(sidebarInk({ preset: "volt", sidebarTop: "#5B21B6", sidebarBottom: "#2E1065" })).toBe("#FFFFFF");
    expect(sidebarInk({ preset: "volt", sidebarTop: "#F5F2EA", sidebarBottom: "#E8E2D3" })).toBe("#111827");
  });
});

describe("brandingCss", () => {
  it("is empty for an uncustomised preset", () => {
    expect(brandingCss({ preset: "kiboup" })).toBe("");
  });

  it("puts surfaces on light mode only and a readable ink on the custom primary", () => {
    const css = brandingCss({ preset: "volt", primary: "#F59E0B", background: "#FFFFFF" });
    expect(css).toBe(
      'html[data-flavor]:not([data-theme="dark"]){--primary:#F59E0B;--primary-foreground:#111827;--brand-b:#F59E0B;--background:#FFFFFF;}',
    );
  });

  it("paints the sidebar gradient and its ink in both modes", () => {
    const css = brandingCss({ preset: "volt", sidebarTop: "#14532D", sidebarBottom: "#052E16", font: "serif" });
    expect(css).toContain("html[data-flavor][data-theme]{");
    expect(css).toContain("--sidebar-bg:linear-gradient(180deg, #14532D 0%, #052E16 100%);");
    expect(css).toContain("--sidebar-fg:#FFFFFF;");
    expect(css).toContain('--font-display:var(--font-face-display, "Source Serif 4")');
  });
});

describe("sidebarMuted", () => {
  it("softens the ink only while it stays AA on both stops", () => {
    const dark = { preset: "volt" as const, sidebarTop: "#1F2937", sidebarBottom: "#111827" };
    expect(sidebarMuted(dark, "#FFFFFF")).toContain("color-mix");
    const mid = { preset: "volt" as const, sidebarTop: "#7C3AED", sidebarBottom: "#2563EB" };
    expect(sidebarMuted(mid, "#FFFFFF")).toBe("#FFFFFF");
  });
});
