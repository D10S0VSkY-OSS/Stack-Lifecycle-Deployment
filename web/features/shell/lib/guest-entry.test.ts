import { describe, expect, it } from "vitest";
import { guestEntry } from "./guest-entry";

describe("guestEntry", () => {
  it("sends guests on the home to the landing and anywhere else to sign-in", () => {
    expect(guestEntry("/")).toBe("/welcome");
    expect(guestEntry("/deploys")).toBe("/auth/login");
    expect(guestEntry("/w/acme")).toBe("/auth/login");
  });
});
