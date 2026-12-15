import { describe, expect, it } from "vitest";
import { nameTaken, nextName, suggestName, tagSuggestions, withCurrent } from "./deploy-inference";

describe("deployment inference", () => {
  it("suggests stack-environment within the name rule", () => {
    expect(suggestName("pulumi-sqs", "dev")).toBe("pulumi-sqs-dev");
    expect(suggestName("aws_vpc", "")).toBe("aws_vpc");
    expect(suggestName("a.b", "pro env")).toBe("a-b-pro-env");
    expect(suggestName("x".repeat(99), "dev")).toHaveLength(100);
  });

  it("keeps a name the user typed and follows the suggestion otherwise", () => {
    expect(nextName("", "", "s-dev")).toBe("s-dev");
    expect(nextName("s-dev", "s-dev", "s-pro")).toBe("s-pro");
    expect(nextName("mine", "s-dev", "s-pro")).toBe("mine");
  });

  it("finds a name taken only on the same stack, project and environment", () => {
    const deploys = [{ name: "vpc-dev", stack_name: "vpc", squad: "team", environment: "dev" }];
    expect(nameTaken(deploys, deploys[0])).toBe(true);
    expect(nameTaken(deploys, { ...deploys[0], environment: "pro" })).toBe(false);
    expect(nameTaken(deploys, { ...deploys[0], squad: "other" })).toBe(false);
  });

  it("offers each workspace tag once", () => {
    expect(tagSuggestions([{ tags: ["b", "a"] }, { tags: ["a"] }, { tags: null }])).toEqual(["a", "b"]);
  });

  it("keeps the current value among the options", () => {
    expect(withCurrent(["main"], "old")).toEqual(["old", "main"]);
    expect(withCurrent(["main"], "main")).toEqual(["main"]);
    expect(withCurrent(["main"], "")).toEqual(["main"]);
  });
});
