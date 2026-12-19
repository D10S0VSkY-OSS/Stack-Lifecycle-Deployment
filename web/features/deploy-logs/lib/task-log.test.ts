import { describe, expect, it } from "vitest";
import { isRunning, taskLog } from "./task-log";

describe("task log", () => {
  it("flattens list and string stdout", () => {
    expect(taskLog({ state: "SUCCESS", module: { stdout: ["a", "b"] } })).toBe("a\nb");
    expect(taskLog({ state: "SUCCESS", module: { stdout: "plain" } })).toBe("plain");
    expect(taskLog(undefined)).toBe("");
  });

  it("knows which states are still running", () => {
    for (const step of ["PENDING", "PULLING", "GET_VARS_AS_JSON", "APPLYING", "DESTROYING"])
      expect(isRunning(step)).toBe(true);
    expect(isRunning("FAILURE")).toBe(false);
    expect(isRunning("SUCCESS")).toBe(false);
    expect(isRunning(undefined)).toBe(false);
  });
});
