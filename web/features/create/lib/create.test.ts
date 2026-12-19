import { beforeEach, describe, expect, it, vi } from "vitest";
import { sld } from "@/lib/sld";
import { createApi, type CreateApi } from "./api";
import { saveAndPlan } from "./flow";
import { boxes, fill, planSummary, ProposalSchema } from "./proposal";
import { stepStates } from "./steps";

vi.mock("@/lib/sld", () => ({ sld: vi.fn() }));

const proposal = ProposalSchema.parse({
  action: "propose_stack",
  stack_name: "gcp_tienda",
  official: true,
  spec: { summary: "Una red" },
  modules: [{ id: "red", source: "a/b/c", version: "1.0.0", official: true }],
});
const place = { project: "team", environment: "e1" };

describe("planSummary", () => {
  it("reads the figures through the colours, and the last plan wins", () => {
    const log =
      "Plan: 9 to add, 0 to change, 0 to destroy.\n\u001b[1mPlan:\u001b[0m 3 to add, 1 to change, 2 to destroy.";
    expect(planSummary(log)).toEqual({ add: 3, change: 1, destroy: 2 });
    expect(planSummary("No changes. Your infrastructure matches")).toEqual({
      add: 0,
      change: 0,
      destroy: 0,
    });
    expect(planSummary("Error: nope")).toBeNull();
  });
});

describe("what the person fills in", () => {
  const variables = [
    { name: "project_id", value: "" },
    { name: "bucket_name", value: " ", description: "Nombre del bucket" },
    { name: "region", value: "us-central1" },
  ];
  const asked = { ...proposal, spec: { summary: "", cloud: "gcp", variables } };
  const left = ProposalSchema.parse(asked);

  it("asks for every empty text; the Google project may stay empty", () => {
    expect(boxes(left)).toEqual([
      { name: "project_id", label: "project_id", optional: true },
      { name: "bucket_name", label: "Nombre del bucket", optional: false },
    ]);
  });

  it("sends what was typed and leaves the rest alone", () => {
    const sent = fill(left, { bucket_name: " fotos ", region: "no" }).spec.variables;
    expect(sent.map((v) => v.value)).toEqual(["", "fotos", "us-central1"]);
  });
});

describe("stepStates", () => {
  const of = (stage: Parameters<typeof stepStates>[0]["stage"], action: string) =>
    stepStates({ status: "sent", failed: false, stage, action });

  it("stops at the person's decision once planned", () => {
    expect(of("planned", "plan")).toMatchObject({
      plan: "done",
      approve: "waiting",
      create: "todo",
    });
  });

  it("tells a plan that failed from a creation that failed", () => {
    expect(of("failed", "plan")).toMatchObject({ plan: "failed", approve: "todo" });
    expect(of("failed", "apply")).toMatchObject({ approve: "done", create: "failed" });
    expect(of("pending", "apply").create).toBe("running");
  });

  it("marks saving as the step that failed", () => {
    expect(stepStates({ status: "saving", failed: true }).save).toBe("failed");
  });
});

describe("saveAndPlan", () => {
  const api = { save: vi.fn(), plan: vi.fn(), create: vi.fn() };
  const run = () =>
    saveAndPlan(proposal, place, api as unknown as CreateApi, async () => undefined);
  beforeEach(() => Object.values(api).forEach((f) => f.mockReset()));

  it("saves, plans and never creates; a second start while it runs does nothing", async () => {
    api.save.mockResolvedValue({ review_url: "" });
    await Promise.all([run(), run()]);
    expect(api.save).toHaveBeenCalledTimes(1);
    expect(api.plan).toHaveBeenCalledWith(proposal, place);
    expect(api.create).not.toHaveBeenCalled();
  });

  it("does not plan what was not saved, and can be tried again", async () => {
    api.save.mockRejectedValueOnce(new Error("no"));
    await run();
    expect(api.plan).not.toHaveBeenCalled();
    api.save.mockResolvedValue({ review_url: "" });
    await run();
    expect(api.plan).toHaveBeenCalledTimes(1);
  });
});

describe("createApi.plan", () => {
  const api = vi.mocked(sld);
  const sent = () => api.mock.calls.filter(([, init]) => init?.method === "POST");
  beforeEach(() => api.mockReset());

  it("starts a new deployment with a plan and sends only what the API takes", async () => {
    api.mockResolvedValue({ items: [] });
    await createApi("acme").plan(proposal, { ...place, ready: true } as typeof place);
    expect(sent()).toHaveLength(1);
    expect(JSON.parse(String(sent()[0][1]?.body))).toEqual({
      name: "gcp_tienda",
      stack: "gcp_tienda",
      ...place,
      plan_only: true,
    });
  });

  it("plans again what is already there", async () => {
    api.mockResolvedValue({ items: [{ id: "7", environment_id: "e1" }] });
    await createApi("acme").plan(proposal, place);
    expect(sent().map(([path]) => path)).toEqual(["/api/v2/workspaces/acme/deployments/7/plans"]);
  });
});
