import { describe, expect, it } from "vitest";
import { memberAvatarSrc } from "./avatar";

describe("memberAvatarSrc", () => {
  it("names the member's photo in the workspace", () => {
    expect(memberAvatarSrc("acme", "sso_ana_1a2b3c4d")).toBe(
      "/api/api/v2/workspaces/acme/avatars/sso_ana_1a2b3c4d",
    );
  });

  it("never builds a path out of an odd username or no workspace", () => {
    expect(memberAvatarSrc("acme", "../me")).toBeUndefined();
    expect(memberAvatarSrc("", "ana")).toBeUndefined();
  });
});
