import { describe, expect, it } from "vitest";
import { groupPermissions } from "./api";

describe("groupPermissions", () => {
  it("groups by resource, sorted", () => {
    expect(groupPermissions(["stacks:read", "deployments:apply", "stacks:write"])).toEqual([
      ["deployments", ["deployments:apply"]],
      ["stacks", ["stacks:read", "stacks:write"]],
    ]);
  });
});
