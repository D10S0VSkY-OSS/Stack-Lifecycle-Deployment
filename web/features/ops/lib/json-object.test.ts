import { describe, expect, it } from "vitest";
import { parseJsonObject } from "./json-object";

describe("parseJsonObject", () => {
  it("reads objects and treats blank as empty", () => {
    expect(parseJsonObject('{"days": 90}')).toEqual({ days: 90 });
    expect(parseJsonObject("  ")).toEqual({});
  });

  it("rejects invalid JSON, arrays and scalars", () => {
    expect(parseJsonObject("{oops")).toBeNull();
    expect(parseJsonObject("[1]")).toBeNull();
    expect(parseJsonObject("3")).toBeNull();
  });
});
