import { describe, expect, it } from "vitest";
import type { Steps } from "../types";
import {
  addStep,
  connect,
  disconnect,
  moveToStage,
  needsOf,
  removeStep,
  stagesOf,
  wouldCycle,
} from "./definition";
import { graphEdges, layoutPositions } from "./layout";
import { TEMPLATES, availableTemplates } from "./templates";

const base: Steps = {
  a: { stack_name: "aws_a", environment: "dev" },
  b: { stack_name: "aws_b", environment: "pre", needs: ["a"] },
};

describe("workflow definition edits", () => {
  it("adds a step after another with a unique key", () => {
    const { steps, key } = addStep(base, "approval", "b", "pro");
    expect(key).toBe("approval_1");
    expect(steps[key]).toMatchObject({ kind: "approval", needs: ["b"], stage: "pro" });
    expect(addStep(steps, "approval").key).toBe("approval_2");
  });

  it("connects with a branch label and refuses cycles", () => {
    const withC = addStep(base, "rollback").steps;
    const linked = connect(withC, "b", "rollback_1", "failure");
    expect(linked.rollback_1).toMatchObject({ needs: ["b"], when: "failure" });
    expect(wouldCycle(linked, "b", "a")).toBe(true);
    expect(connect(linked, "b", "a")).toBe(linked);
    const unlinked = disconnect(linked, "b", "rollback_1").rollback_1;
    expect(unlinked?.needs).toEqual([]);
    expect(unlinked?.when).toBeUndefined();
  });

  it("removes a step and every reference to it", () => {
    const steps: Steps = {
      ...base,
      a: { ...base.a, on_failure: ["r"] },
      r: { kind: "rollback", target: "a", needs: ["a"] },
    };
    const next = removeStep(steps, "a");
    expect(Object.keys(next)).toEqual(["b", "r"]);
    expect(next.b?.needs).toEqual([]);
    expect(next.r?.target).toBeUndefined();
  });

  it("folds on_failure into needs and moves cards between stages", () => {
    expect(needsOf({ ...base, b: { ...base.b, on_failure: ["c"] }, c: {} }, "c")).toEqual(["b"]);
    const moved = moveToStage(base, "b", "pro");
    expect(moved.b).toMatchObject({ stage: "pro", environment: "pro" });
    expect(stagesOf({ x: { stage: "qa" } })).toEqual(["dev", "pre", "pro", "qa"]);
  });
});

describe("layout and templates", () => {
  it("lays out left to right and keeps saved positions", () => {
    const nodes = [
      { key: "a", needs: [] },
      { key: "b", needs: ["a"], position: { x: 5, y: 6 } },
    ];
    const pos = layoutPositions(nodes);
    expect(pos.get("b")).toEqual({ x: 5, y: 6 });
    expect(graphEdges(nodes)).toEqual([{ id: "a->b", source: "a", target: "b", when: "success" }]);
  });

  it("every template is a DAG over its own keys", () => {
    const stacks = ["localstack-s3", "localstack-sqs", "localstack-dynamodb", "localstack-lambda"];
    for (const id of availableTemplates(stacks)) {
      const steps = TEMPLATES[id](stacks);
      for (const [key, step] of Object.entries(steps)) {
        for (const dep of step.needs ?? []) expect(steps[dep], `${id}.${key}`).toBeDefined();
        expect(wouldCycle(steps, key, key)).toBe(true);
      }
    }
    expect(TEMPLATES.localstack(stacks).queue?.stack_name).toBe("localstack-sqs");
    expect(availableTemplates(["net"])).not.toContain("localstack");
  });
});
