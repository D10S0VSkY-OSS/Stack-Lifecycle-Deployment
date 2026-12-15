import { describe, expect, it } from "vitest";
import type { NavItem } from "@/features/shell/ui/breadcrumb";
import { collapseHubs, HUBS } from "./nav-hubs";

const settings: NavItem = { href: "/settings", icon: "config", label: "settings", group: "admin" };
const overview: NavItem = { href: "/", icon: "overview", label: "overview", group: "workspace" };

describe("collapseHubs", () => {
  it("folds each section's pages into one entry lit on any of them", () => {
    const out = collapseHubs([overview, ...HUBS.security.pages, ...HUBS.admin.pages, settings]);
    expect(out.map((item) => item.label)).toEqual(["overview", "security", "administration", "settings"]);
    expect(out[1]).toMatchObject({ href: "/scans", match: ["/scans", "/policies"] });
  });

  it("opens on the first page the person may see", () => {
    const [, tasks, , , roles] = HUBS.admin.pages;
    const out = collapseHubs([tasks, roles]);
    expect(out).toEqual([{ ...tasks, icon: "roles", label: "administration", match: ["/tasks", "/roles"] }]);
  });

  it("leaves pages outside any section alone", () => {
    expect(collapseHubs([overview, settings])).toEqual([overview, settings]);
  });
});
