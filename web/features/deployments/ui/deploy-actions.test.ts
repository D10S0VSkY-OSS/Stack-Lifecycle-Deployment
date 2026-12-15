import { describe, expect, it } from "vitest";
import { offeredFor } from "./deploy-actions";

describe("offeredFor", () => {
  it("drops teardown and drift for an Ansible deployment only", () => {
    for (const key of ["drift", "destroy", "delete"]) {
      expect(offeredFor("ansible", key)).toBe(false);
      expect(offeredFor("terraform", key)).toBe(true);
    }
    expect(offeredFor("ansible", "forceDelete")).toBe(true);
    expect(offeredFor(undefined, "destroy")).toBe(true);
  });
});

describe("helm and kustomize actions", () => {
  it("destroy but never drift", () => {
    for (const engine of ["helm", "kustomize"]) {
      expect(offeredFor(engine, "destroy")).toBe(true);
      expect(offeredFor(engine, "drift")).toBe(false);
    }
    expect(offeredFor("terraform", "drift")).toBe(true);
  });
});
