import { describe, expect, it } from "vitest";
import { toggled } from "./project-picker";

describe("toggled", () => {
  it("adds and removes projects", () => {
    expect(toggled(["web"], "api")).toEqual(["web", "api"]);
    expect(toggled(["web", "api"], "web")).toEqual(["api"]);
  });
  it("keeps every project apart from named ones", () => {
    expect(toggled(["web", "api"], "*")).toEqual(["*"]);
    expect(toggled(["*"], "web")).toEqual(["web"]);
  });
});
