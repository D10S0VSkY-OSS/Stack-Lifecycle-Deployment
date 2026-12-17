"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { Badge, Button, Card, Label, Select } from "@sld/ui";
import { ConfirmDialog } from "@sld/ui/confirm-dialog";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { useCloudAccounts } from "@/features/cloud-accounts/lib/api";
import { useProjects } from "@/features/onboarding/lib/api";
import { accountOptions } from "@/features/records/ui/launch-scans-card";
import { usePermissions } from "@/features/workspaces/lib/use-permissions";
import { useProjectSlugs } from "@/features/workspaces/lib/use-project-slugs";
import { useIntlTag, useTranslations } from "@/lib/i18n-client";
import {
  canFix, fix, isRunning, rulesOf, stateOf, statusOf, unwatch, watch, type Rule, type RuleAccount, type RuleState,
} from "../lib/rules";
import { schedulesApi } from "../lib/schedules-v2";
import { useGovernance } from "../lib/use-governance";
import { utcIso, whenLabel } from "../lib/when";
import type { ListedPolicy, PolicyTemplateWithParams } from "../types";
import { FixDialog } from "./fix-dialog";
import { RunResources } from "./policy-runs";
import styles from "./rules-panel.module.css";

const BADGE: Record<RuleState, "secondary" | "success" | "destructive"> = {
  off: "secondary", watching: "success", fixing: "destructive",
}; // prettier-ignore

/** The account bindings a rule can run on. */
function useRuleAccounts(ws: string, providers: Set<string>): RuleAccount[] | undefined {
  const accounts = useCloudAccounts(ws).data;
  const slugs = useProjectSlugs(ws);
  const projects = useProjects(ws).data;
  if (!accounts || !slugs || !projects) return undefined;
  return accountOptions(accounts, slugs, "")
    .filter((group) => providers.has(group.provider))
    .flatMap((group) =>
      group.options.filter((o) => o.ready).map((o) => ({
        provider: group.provider,
        id: Number(o.value.split(":")[1]),
        name: o.label,
        // An account every project shares files its rules under the first one.
        project: o.project || (projects[0]?.slug ?? ""),
      })),
    );
}

/** What can be done with the rules of one account; every action refreshes the lists. */
function useRuleActions(account: RuleAccount) {
  const qc = useQueryClient();
  const { ws, api } = useGovernance();
  const schedules = schedulesApi(ws);
  const apis = { policies: api, schedules };
  const onSettled = () => {
    for (const key of ["policies", "schedules", "policy-runs"]) void qc.invalidateQueries({ queryKey: [key] });
  };
  return {
    watch: useMutation({
      mutationFn: async (rules: Rule[]) => {
        const all = await schedules.list();
        for (const rule of rules) await watch(apis, rule, account, all);
      },
      onSettled,
    }),
    fix: useMutation({ mutationFn: (id: number) => fix(apis, id), onSettled }),
    stopFixing: useMutation({ mutationFn: (id: number) => api.change(id, { mode: "detect" }), onSettled }),
    remove: useMutation({ mutationFn: async (id: number) => unwatch(apis, id, await schedules.list()), onSettled }),
  };
}
type Actions = ReturnType<typeof useRuleActions>;

function RuleStatus({ rule }: { rule: Rule }) {
  const t = useTranslations("rules.status");
  const tag = useIntlTag();
  const run = rule.policy?.last_run;
  const { key, count } = statusOf(rule);
  const when = run?.created_at ? whenLabel(utcIso(run.created_at), Date.now(), tag) : "";
  return (
    <span className={`text-sm ${key === "failed" ? "text-destructive" : "text-muted-foreground"}`}>
      {t(key, { count: count ?? 0, when, error: run?.summary?.error ?? run?.status ?? "" })}
    </span>
  );
}

function RuleRow({ rule, account, actions, focused }: { rule: Rule; account: RuleAccount; actions: Actions; focused: boolean }) {
  const t = useTranslations("rules");
  const can = usePermissions();
  const [open, setOpen] = useState(focused);
  const [fixing, setFixing] = useState(false);
  const [removing, setRemoving] = useState(false);
  const common = useTranslations("common");
  const { template, policy } = rule;
  const state = stateOf(rule);
  const found = policy?.last_run?.summary?.resources ?? [];
  const starts = can({ permission: "governance:write" }) && can({ permission: "governance:run" }) && can({ permission: "schedules:write" });
  const id = `rule-${template.key}`;
  const starting = actions.watch.isPending && actions.watch.variables.some((r) => r.template.key === template.key);
  useEffect(() => {
    if (focused) document.getElementById(id)?.scrollIntoView({ block: "center" });
  }, [focused, id]);
  return (
    <li className={styles.row} data-focused={focused || undefined} id={id}>
      <div className={styles.head}>
        <div className={styles.text}>
          <span className={styles.title}>
            {t(`titles.${template.key}`)} <Badge variant={BADGE[state]}>{t(`states.${state}`)}</Badge>
          </span>
          <RuleStatus rule={rule} />
        </div>
        <div className={styles.actions}>
          {state !== "off" && found.length ? (
            <Button aria-expanded={open} onClick={() => setOpen(!open)} size="sm" variant="ghost">{t(open ? "hide" : "show")}</Button>
          ) : null}
          {starts && state === "off" ? (
            <Button disabled={actions.watch.isPending} onClick={() => actions.watch.mutate([rule])} size="sm" variant="outline">
              {starting ? t("starting") : t("watch")}
            </Button>
          ) : null}
          {starts && policy && canFix(rule) ? <Button onClick={() => setFixing(true)} size="sm">{t("fix")}</Button> : null}
          {starts && policy && state === "fixing" ? (
            <Button disabled={actions.stopFixing.isPending} onClick={() => actions.stopFixing.mutate(policy.id)} size="sm">{t("stopFixing")}</Button>
          ) : null}
          {starts && policy && state === "watching" ? (
            <Button disabled={actions.remove.isPending} onClick={() => setRemoving(true)} size="sm" variant="ghost">{t("remove")}</Button>
          ) : null}
        </div>
      </div>
      {open && state !== "off" && policy?.last_run ? (
        <>
          <RunResources run={policy.last_run} />
          {found.length < (policy.last_run.matched_count ?? 0) ? (
            <p className="text-xs text-muted-foreground">{t("resourceNote", { shown: found.length, total: policy.last_run.matched_count ?? 0 })}</p>
          ) : null}
        </>
      ) : null}
      {policy ? (
        <ConfirmDialog
          cancelLabel={common("cancel")}
          confirmLabel={t("remove")}
          onCancel={() => setRemoving(false)}
          onConfirm={() => actions.remove.mutate(policy.id, { onSuccess: () => setRemoving(false) })}
          open={removing}
          pending={actions.remove.isPending}
          title={t(`titles.${template.key}`)}
        >
          {t("removeBody")}
        </ConfirmDialog>
      ) : null}
      {policy ? (
        <FixDialog
          account={account.name}
          error={actions.fix.error?.message}
          onCancel={() => setFixing(false)}
          onConfirm={() => actions.fix.mutate(policy.id, { onSuccess: () => setFixing(false) })}
          open={fixing}
          pending={actions.fix.isPending}
          rule={rule}
        />
      ) : null}
    </li>
  );
}

function AccountRules({ account, templates, policies, focus }: {
  account: RuleAccount;
  templates: PolicyTemplateWithParams[];
  policies: ListedPolicy[];
  focus: string | null;
}) {
  const t = useTranslations("rules");
  const can = usePermissions();
  const actions = useRuleActions(account);
  const rules = rulesOf(templates, policies, account);
  const off = rules.filter((r) => stateOf(r) === "off");
  const writes = can({ permission: "governance:write" }) && can({ permission: "governance:run" }) && can({ permission: "schedules:write" });
  const error = actions.watch.error ?? actions.stopFixing.error ?? actions.remove.error;
  return (
    <>
      {writes && off.length > 1 ? (
        <div>
          <Button disabled={actions.watch.isPending} onClick={() => actions.watch.mutate(off)}>
            {actions.watch.isPending ? t("starting") : t("watchAll", { count: off.length })}
          </Button>
        </div>
      ) : null}
      {error ? <p className="text-sm text-destructive" role="alert">{error.message}</p> : null}
      <ul className={styles.list}>
        {rules.map((rule) => (
          <RuleRow account={account} actions={actions} focused={focus === rule.template.key} key={rule.template.key} rule={rule} />
        ))}
      </ul>
    </>
  );
}

/** One account, its rules in plain words, and two steps: watch, then fix. */
export function RulesPanel({ templates, intro }: { templates: PolicyTemplateWithParams[]; intro: string }) {
  const t = useTranslations("rules");
  const asked = useSearchParams();
  const { ws, api } = useGovernance();
  const accounts = useRuleAccounts(ws, new Set(templates.map((tpl) => tpl.provider)));
  const { data: policies } = useQuery({
    queryKey: ["policies", ws],
    queryFn: () => api.list(),
    enabled: Boolean(ws),
    // Quick while a check runs, calm otherwise.
    refetchInterval: (query) => (query.state.data?.some((p) => isRunning(p.last_run)) ? 4_000 : 30_000),
  });
  const [picked, setPicked] = useState(asked.get("account") ?? "");
  if (!accounts || !policies) return <div className="flex h-32 items-center justify-center"><BrandSpinner size={32} /></div>;
  const keyOf = (a: RuleAccount) => `${a.provider}:${String(a.id)}`;
  const account = accounts.find((a) => keyOf(a) === picked) ?? accounts[0];
  return (
    <Card className="flex flex-col gap-4 p-5">
      <p className="text-sm text-muted-foreground">{intro}</p>
      {account ? (
        <>
          <div className="flex max-w-sm flex-col gap-1.5">
            <Label htmlFor="rules-account">{t("account")}</Label>
            <Select id="rules-account" onChange={(e) => setPicked(e.target.value)} value={keyOf(account)}>
              {accounts.map((a) => <option key={keyOf(a)} value={keyOf(a)}>{a.name}</option>)}
            </Select>
          </div>
          <AccountRules account={account} focus={asked.get("rule")} key={keyOf(account)} policies={policies} templates={templates} />
        </>
      ) : (
        <p className="text-sm">{t("noAccounts")} <Link href="/providers">{t("connect")}</Link></p>
      )}
    </Card>
  );
}
