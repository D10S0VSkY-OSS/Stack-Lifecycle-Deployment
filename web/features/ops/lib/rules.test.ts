import { describe, expect, it, vi } from "vitest";
import type { ListedPolicy, PolicyRun, PolicyTemplateWithParams } from "../types";
import { canFix, fix, rulesOf, stateOf, statusOf, templateFor, unwatch, watch } from "./rules";

const template = (key: string, provider = "gcp", fixes: string | null = "disable") =>
  ({ key, provider, fix: fixes, scan_checks: [`check_${key}`] }) as unknown as PolicyTemplateWithParams;
const run = (over: Partial<PolicyRun>) => ({ status: "SUCCESS", mode: "detect", matched_count: 2, acted_count: 0, ...over }) as PolicyRun;
const policy = (over: Partial<ListedPolicy>) =>
  ({ id: 5, provider: "gcp", account_id: 1, template_key: "ssh", mode: "detect", enabled: true, last_run: run({}), ...over }) as ListedPolicy;
const ACCOUNT = { provider: "gcp", id: 1, name: "sandbox", project: "web" };

function apis(failAt?: string) {
  const calls: string[] = [];
  const step = (name: string, answer: unknown = {}) => vi.fn(async (...args: unknown[]) => {
    calls.push(`${name} ${JSON.stringify(args)}`);
    if (name === failAt) throw new Error(name);
    return answer;
  });
  return {
    calls,
    policies: { create: step("create", { id: "9" }), change: step("change"), run: step("run"), remove: step("remove") },
    schedules: { create: step("schedule"), remove: step("unschedule") },
  } as unknown as Parameters<typeof watch>[0] & { calls: string[] };
}

describe("rulesOf", () => {
  it("lists the account's templates and never hides a policy that acts", () => {
    const rules = rulesOf([template("ssh"), template("disks"), template("ec2", "aws")], [
      policy({}), policy({ id: 6, mode: "enforce" }), policy({ id: 7, account_id: 2, template_key: "disks" }),
    ], ACCOUNT);
    expect(rules.map((r) => [r.template.key, r.policy?.id])).toEqual([["ssh", 6], ["disks", undefined]]);
    expect(rules.map(stateOf)).toEqual(["fixing", "off"]);
  });
});

describe("canFix", () => {
  it("needs a finished check that found something, and a template that can fix", () => {
    expect(canFix({ template: template("ssh"), policy: policy({}) })).toBe(true);
    expect(canFix({ template: template("ssh"), policy: policy({ last_run: run({ status: "RUNNING" }) }) })).toBe(false);
    expect(canFix({ template: template("ssh"), policy: policy({ last_run: run({ matched_count: 0 }) }) })).toBe(false);
    expect(canFix({ template: template("ssh", "gcp", null), policy: policy({}) })).toBe(false);
    expect(canFix({ template: template("ssh") })).toBe(false);
  });
});

describe("statusOf", () => {
  it("tells a failed check from a clean one", () => {
    const of = (over: Partial<PolicyRun>) => statusOf({ template: template("ssh"), policy: policy({ last_run: run(over) }) });
    expect(of({ status: "FAILED", matched_count: 0 }).key).toBe("failed");
    expect(of({ matched_count: 0 }).key).toBe("clean");
    expect(of({})).toEqual({ key: "found", count: 2 });
    expect(of({ mode: "enforce", acted_count: 2 })).toEqual({ key: "fixed", count: 2 });
  });
});

describe("watch", () => {
  it("creates a watcher, schedules it daily and runs it, never enforcing", async () => {
    const api = apis();
    await watch(api, { template: template("ssh") }, ACCOUNT, []);
    expect(api.calls.map((c) => c.split(" ")[0])).toEqual(["create", "schedule", "run"]);
    expect(api.calls[0]).toContain('"mode":"detect"');
    expect(api.calls[1]).toContain('"policy_id":9');
  });
  it("carries on after a failure without a second policy", async () => {
    const api = apis();
    await watch(api, { template: template("ssh"), policy: policy({}) }, ACCOUNT, []);
    expect(api.calls.map((c) => c.split(" ")[0])).toEqual(["schedule", "run"]);
  });
  it("turns a paused enforcing policy back on as a watcher", async () => {
    const api = apis();
    const schedules = [{ id: "3", target_kind: "policy", target_id: "5" }] as Parameters<typeof watch>[3];
    await watch(api, { template: template("ssh"), policy: policy({ enabled: false, mode: "enforce" }) }, ACCOUNT, schedules);
    expect(api.calls[0]).toContain('"mode":"detect"');
    expect(api.calls.map((c) => c.split(" ")[0])).toEqual(["change", "run"]);
  });
});

it("fixes only by asking for enforce, and unwatch leaves no schedule behind", async () => {
  const api = apis();
  await fix(api, 5);
  expect(api.calls).toEqual(['change [5,{"mode":"enforce"}]', "run [5]"]);
  const gone = apis();
  await unwatch(gone, 5, [{ id: "3", target_kind: "policy", target_id: "5" }, { id: "4", target_kind: "deploy", target_id: "5" }] as Parameters<typeof unwatch>[2]);
  expect(gone.calls).toEqual(['unschedule ["3"]', "remove [5]"]);
});

it("leads a finding to its template", () => {
  expect(templateFor([template("ssh")], "check_ssh")?.key).toBe("ssh");
  expect(templateFor([template("ssh")], undefined)).toBeUndefined();
});
