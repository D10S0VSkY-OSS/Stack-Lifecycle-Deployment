import { statSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { APP_ROUTES, appHref, boardPath } from "./app-routes";
import { runUiAction, type UiActionDeps } from "./ui-actions";

function deps(): UiActionDeps {
  return { push: vi.fn(), setTheme: vi.fn(), highlight: vi.fn() };
}

afterEach(() => vi.restoreAllMocks());

describe("assistant UI actions", () => {
  it("navigates to known pages with their filters", () => {
    const d = deps();
    expect(runUiAction({ action: "navigate", path: "/deploys/42?panel=logs" }, d)).toBe(true);
    expect(runUiAction({ action: "navigate", path: boardPath({ status: "failed" }) }, d)).toBe(true);
    expect(d.push).toHaveBeenNthCalledWith(1, "/deploys/42?panel=logs");
    expect(d.push).toHaveBeenNthCalledWith(2, "/deploys?status=failed");
  });

  it.each([
    "https://evil.example/deploys",
    "//evil.example",
    "/deploys/../users",
    "/deploys/%2e%2e",
    "/deploys/abc",
    "/tasks/.hidden",
    "/admin",
    "/deploys?token=x",
    "/deploys#x",
    "deploys",
  ])("refuses %s", (path) => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const d = deps();
    expect(runUiAction({ action: "navigate", path }, d)).toBe(false);
    expect(d.push).not.toHaveBeenCalled();
    expect(warn).toHaveBeenCalled();
  });

  it("ignores and logs unknown actions, even prototype names", () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const d = deps();
    for (const action of ["destroy", "apply", "constructor", "__proto__", 42])
      expect(runUiAction({ action }, d)).toBe(false);
    expect(runUiAction(null, d)).toBe(false);
    expect(warn).toHaveBeenCalledTimes(6);
    expect(Object.values(d).some((fn) => vi.mocked(fn).mock.calls.length)).toBe(false);
  });

  it("switches the theme and highlights only allowlisted buttons", () => {
    vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const d = deps();
    expect(runUiAction({ action: "toggle_theme", theme: "dark" }, d)).toBe(true);
    expect(runUiAction({ action: "toggle_theme" }, d)).toBe(true);
    expect(runUiAction({ action: "toggle_theme", theme: "pink" }, d)).toBe(false);
    expect(d.setTheme).toHaveBeenNthCalledWith(1, "dark");
    expect(d.setTheme).toHaveBeenNthCalledWith(2);
    expect(runUiAction({ action: "highlight", target: "destroy" }, d)).toBe(true);
    expect(runUiAction({ action: "highlight", target: "a\"]" }, d)).toBe(false);
    expect(d.highlight).toHaveBeenCalledExactlyOnceWith("destroy");
  });

  it("has a page for every route", () => {
    const pages = join(__dirname, "../../../app/(app)");
    for (const route of APP_ROUTES) {
      const dir = join(pages, route.replace(/\{id\}|\{key\}/g, "[id]"));
      expect(statSync(join(dir, "page.tsx")).isFile(), route).toBe(true);
    }
    expect(appHref("/stacks/")).toBe("/stacks");
  });
});
