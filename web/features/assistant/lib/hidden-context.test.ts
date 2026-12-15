import { describe, expect, it } from "vitest";
import { screenContext, visibleText, withContext } from "./hidden-context";

describe("hidden context", () => {
  it("sends the data but shows only the question", () => {
    const sent = withContext("Why did it fail?", "```log\nError: timeout\n```");
    expect(sent).toContain("Error: timeout");
    expect(visibleText(sent)).toBe("Why did it fail?");
    expect(visibleText("plain question")).toBe("plain question");
  });
});

describe("screenContext", () => {
  it("names the deployment open on screen", () => {
    expect(screenContext("/deploys/42")).toContain("deployment 42");
  });

  it("says nothing elsewhere", () => {
    expect(screenContext("/deploys")).toBeNull();
    expect(screenContext("/stacks")).toBeNull();
  });
});
