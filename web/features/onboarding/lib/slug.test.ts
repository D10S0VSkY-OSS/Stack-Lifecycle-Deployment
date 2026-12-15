import { describe, expect, it } from "vitest";
import { SLUG_PATTERN, slugFrom } from "./slug";

describe("slugFrom", () => {
  it.each([
    ["Acme Platform", "acme-platform"],
    ["  Ñandú & Co. ", "nandu-co"],
    ["x".repeat(50), "x".repeat(40)],
  ])("%j → %j", (name, slug) => {
    expect(slugFrom(name)).toBe(slug);
    expect(new RegExp(SLUG_PATTERN).test(slug)).toBe(true);
  });
});
