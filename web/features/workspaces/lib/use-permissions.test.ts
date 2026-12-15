import { describe, expect, it } from "vitest";
import { holds } from "./use-permissions";

const held = { somewhere: ["deployments:write", "members:read"], workspace: ["members:read"] };

describe("holds", () => {
  it("allows what needs nothing and refuses while unknown", () => {
    expect(holds(undefined)).toBe(true);
    expect(holds(undefined, { permission: "deployments:read" })).toBe(false);
  });

  it("tells somewhere from the whole workspace", () => {
    expect(holds(held, { permission: "deployments:write" })).toBe(true);
    expect(holds(held, { permission: "deployments:write", workspace: true })).toBe(false);
    expect(holds(held, { permission: "members:read", workspace: true })).toBe(true);
    expect(holds(held, { permission: "roles:read" })).toBe(false);
  });
});
