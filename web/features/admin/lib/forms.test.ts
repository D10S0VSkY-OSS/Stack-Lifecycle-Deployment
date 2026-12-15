import { describe, expect, it } from "vitest";
import {
  groupSettings, integrationPayload, passwordSchema, roleSchema, settingsValues,
} from "./forms";
import type { SettingItem } from "../types";

const item = (key: string, category: string): SettingItem =>
  ({ key, category, label: key, secret: false, has_value: false, value: "" });

describe("admin forms", () => {
  it("orders settings categories like the legacy dashboard", () => {
    const groups = groupSettings([item("X", "zeta"), item("M", "mcp"), item("G", "general")]);
    expect(groups.map(([c]) => c)).toEqual(["general", "mcp", "zeta"]);
  });

  it("drops blank settings so stored secrets are kept", () => {
    expect(settingsValues({ A: "1", B: "  ", C: "" })).toEqual({ A: "1" });
  });

  it("enforces the API password policy and confirmation", () => {
    expect(passwordSchema.safeParse({ passwd: "Password08@", confirm: "Password08@" }).success).toBe(true);
    expect(passwordSchema.safeParse({ passwd: "password08@", confirm: "password08@" }).success).toBe(false);
    expect(passwordSchema.safeParse({ passwd: "Password08@", confirm: "x" }).success).toBe(false);
  });

  it("rejects role keys with unsafe characters", () => {
    const base = { label: "L", description: "", capabilities: [] };
    expect(roleSchema.safeParse({ ...base, key: "platform_ro" }).success).toBe(true);
    expect(roleSchema.safeParse({ ...base, key: "bad key" }).success).toBe(false);
  });

  it("omits an empty token on edit and keeps it on create", () => {
    const form = { name: "g", provider: "gitlab", base_url: "", username: "", token: "", squad: "" };
    expect(integrationPayload(form, true)).not.toHaveProperty("token");
    expect(integrationPayload(form, false)).toMatchObject({ token: "", squad: ["*"], base_url: null });
  });
});
