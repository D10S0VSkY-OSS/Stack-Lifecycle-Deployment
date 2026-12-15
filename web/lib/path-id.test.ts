import { describe, expect, it } from "vitest";
import { hasDotSegment, isNumericId, pathId, pathKey } from "./path-id";

describe("path ids", () => {
  it("accepts numeric ids", () => {
    expect(pathId(42)).toBe("42");
    expect(pathId("7")).toBe("7");
  });

  it("rejects traversal and non-numeric ids", () => {
    for (const bad of ["../users", "1/../../x", "%2e%2e", "1%2f..", "", "1.5", " 1", "abc"]) {
      expect(isNumericId(bad)).toBe(false);
      expect(() => pathId(bad)).toThrow();
    }
  });

  it("encodes keys as one segment and rejects dot segments", () => {
    expect(pathKey("c0ffee-12_ab")).toBe("c0ffee-12_ab");
    expect(pathKey("aws_vpc.v2")).toBe("aws_vpc.v2");
    for (const bad of ["..", ".", ".hidden", "%2e%2e", "%2E.", "a%2fb", "a/b", "a\\b", "a?b", "a#b", ""]) {
      expect(() => pathKey(bad)).toThrow();
    }
  });

  it("detects dot segments in whole paths", () => {
    expect(hasDotSegment("/api/v1/scans/../users")).toBe(true);
    expect(hasDotSegment("/api/v1/scans/%2e%2e/users")).toBe(true);
    expect(hasDotSegment("/api/v1/scans/1%2F..%2Fx")).toBe(true);
    expect(hasDotSegment("/api/v1/scans/12?q=../x")).toBe(false);
    expect(hasDotSegment("/api/v1/stacks/?limit=100")).toBe(false);
  });
});
