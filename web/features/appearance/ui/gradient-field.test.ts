import { describe, expect, it } from "vitest";
import { withFallback } from "./gradient-field";

describe("withFallback", () => {
  it("fills the stop not picked yet, so a single custom stop still saves a gradient", () => {
    expect({ ...withFallback({ top: undefined, bottom: undefined }), top: "#5B21B6" }).toEqual({
      top: "#5B21B6",
      bottom: "#111827",
    });
    expect(withFallback({ top: "#14532D", bottom: "#052E16" })).toEqual({ top: "#14532D", bottom: "#052E16" });
  });
});
