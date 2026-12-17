import type { ScheduleV2 } from "@/lib/sld";
import type { ListedPolicy, PolicyRun, PolicyTemplateWithParams } from "../types";
import type { governanceApi } from "./governance-v2";
import type { schedulesApi } from "./schedules-v2";

/** One binding of a cloud account, the thing a rule runs on. */
export interface RuleAccount {
  provider: string;
  id: number;
  name: string;
  /** Slug of the project the rule is filed under. */
  project: string;
}

export interface Rule {
  template: PolicyTemplateWithParams;
  policy?: ListedPolicy;
}
export type RuleState = "off" | "watching" | "fixing";

/** Every day; the API refuses anything more often than three hours. */
export const DAILY = "0 6 * * *";
const ACTIVE = new Set(["PENDING", "RUNNING"]);
/** What a provider cannot give back. */
const FINAL = new Set(["delete", "release"]);

/** The rules an account can have: one per template, with its policy if it has one. An
 *  enforcing policy wins over a watching one, so what acts is never hidden. */
export function rulesOf(templates: PolicyTemplateWithParams[], policies: ListedPolicy[], account: RuleAccount): Rule[] {
  const mine = policies.filter((p) => p.provider === account.provider && p.account_id === account.id);
  return templates
    .filter((t) => t.provider === account.provider)
    .map((template) => {
      const found = mine.filter((p) => p.template_key === template.key);
      return { template, policy: found.find((p) => p.enabled && p.mode === "enforce") ?? found.find((p) => p.enabled) ?? found[0] };
    });
}

export function stateOf({ policy }: Rule): RuleState {
  if (!policy?.enabled) return "off";
  return policy.mode === "enforce" ? "fixing" : "watching";
}

/** Only what a finished check saw can be fixed: nobody approves an unseen list. */
export const canFix = (rule: Rule) =>
  Boolean(rule.template.fix) && stateOf(rule) === "watching" &&
  rule.policy?.last_run?.status === "SUCCESS" && (rule.policy.last_run.matched_count ?? 0) > 0;

export const isFinal = (fix: string | null) => FINAL.has(fix ?? "");
export const isRunning = (run: PolicyRun | null | undefined) => ACTIVE.has(run?.status ?? "");

/** The message key and count that sum up a rule's newest run. */
export function statusOf(rule: Rule): { key: string; count?: number } {
  const run = rule.policy?.last_run;
  if (stateOf(rule) === "off") return { key: "off" };
  if (!run) return { key: "waiting" };
  if (isRunning(run)) return { key: "running" };
  if (run.status !== "SUCCESS") return { key: "failed" };
  if (run.mode === "enforce" && run.acted_count) return { key: "fixed", count: run.acted_count };
  return run.matched_count ? { key: "found", count: run.matched_count } : { key: "clean" };
}

type Apis = { policies: ReturnType<typeof governanceApi>; schedules: ReturnType<typeof schedulesApi> };
const scheduleOf = (schedules: ScheduleV2[], id: number) =>
  schedules.filter((s) => s.target_kind === "policy" && s.target_id === String(id));

/** Watch: the policy (detect), its daily schedule and a first run. Each step is skipped when
 *  already there, so trying again after a failure carries on where it stopped. */
export async function watch(apis: Apis, rule: Rule, account: RuleAccount, schedules: ScheduleV2[]) {
  let id = rule.policy?.id;
  if (id === undefined) {
    const made = await apis.policies.create({
      name: rule.template.key, template_key: rule.template.key, params: {}, mode: "detect",
      provider: account.provider, account_id: account.id, squad: account.project, enabled: true,
    });
    id = Number(made.id);
  } else if (!rule.policy?.enabled) {
    // Back as a watcher: turning a rule on never starts fixing.
    await apis.policies.change(id, { enabled: true, mode: "detect" });
  }
  if (!scheduleOf(schedules, id).length) {
    await apis.schedules.create({ action: "custodian", cron: DAILY, timezone: "UTC", policy_id: id });
  }
  await apis.policies.run(id);
}

/** Fix now and on every daily run. */
export async function fix(apis: Apis, policyId: number) {
  await apis.policies.change(policyId, { mode: "enforce" });
  await apis.policies.run(policyId);
}

/** Stop: its schedules first, so none is left pointing at a policy that is gone. */
export async function unwatch(apis: Apis, policyId: number, schedules: ScheduleV2[]) {
  for (const schedule of scheduleOf(schedules, policyId)) await apis.schedules.remove(schedule.id);
  await apis.policies.remove(policyId);
}

/** The template that fixes a finding, by the scanner's check id (scans before it have none). */
export const templateFor = (templates: PolicyTemplateWithParams[], checkId: string | undefined) =>
  checkId ? templates.find((t) => t.scan_checks.includes(checkId)) : undefined;
