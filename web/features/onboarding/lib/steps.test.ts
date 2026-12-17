import { expect, it } from "vitest";
import { nextStep, pending, type Done } from "./steps";

const none: Done = { project: false, git: false, cloud: false, stack: false, deploy: false };

it("goes to the first step neither done nor skipped", () => {
  expect(nextStep(none, new Set())).toBe("project");
  expect(nextStep({ ...none, project: true }, new Set())).toBe("git");
  expect(nextStep({ ...none, project: true }, new Set(["git"]))).toBe("cloud");
  expect(nextStep({ project: true, git: true, cloud: true, stack: true, deploy: true }, new Set())).toBe("deploy");
});

it("does not count Git as missing", () => {
  expect(pending(none)).toBe(4);
  expect(pending({ ...none, project: true, cloud: true })).toBe(2);
});
