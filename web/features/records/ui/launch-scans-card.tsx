"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";
import { Button, Card, Label } from "@sld/ui";
import { useCloudAccounts, type Account } from "@/features/cloud-accounts/lib/api";
import { useStacks } from "@/features/stacks/lib/queries";
import { useProjectSlugs } from "@/features/workspaces/lib/use-project-slugs";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";
import { scansApi } from "../lib/scans-v2";
import { DailyScan } from "./daily-scan";

const SCANNABLE = ["aws", "gcp", "azure", "kubernetes"] as const;
type Option = { value: string; label: string; ready: boolean; project: string };

/** One option per binding, `provider:legacyId`; without an environment the API refuses it. */
export function accountOptions(accounts: Account[], slugs: Map<string, string>, noEnv: string) {
  return SCANNABLE.map((provider) => ({
    provider,
    options: accounts
      .filter((a) => a.provider === provider)
      .flatMap((a) =>
        a.bindings.map((b): Option => {
          const where = b.all_projects ? "*" : (slugs.get(b.project_id ?? "") ?? "");
          const ready = Boolean(b.environment_id);
          const label = [a.name, where].filter(Boolean).join(" · ") + (ready ? "" : ` (${noEnv})`);
          return { value: `${provider}:${b.legacy_id}`, label, ready, project: b.all_projects ? "" : where };
        }),
      ),
  })).filter((group) => group.options.length > 0);
}

const SELECT = "h-10 rounded-md border border-input bg-background px-3 text-sm";

function AccountScan({ ws, onStarted }: { ws: string; onStarted: () => void }) {
  const copy = useTranslations("screens.scans");
  const names = useTranslations("cloudAccounts.providers");
  const accounts = useCloudAccounts(ws).data ?? [];
  const slugs = useProjectSlugs(ws);
  const groups = accountOptions(accounts, slugs ?? new Map(), copy("noEnvironment"));
  const [picked, setPicked] = useState("");
  const scan = useMutation({
    mutationFn: () => {
      const [provider, id] = picked.split(":");
      return scansApi(ws).scanAccount(provider, Number(id));
    },
    onSuccess: onStarted,
  });
  return (
    <section className="flex flex-col gap-2">
      <Label htmlFor="sc-acc">{copy("account")}</Label>
      <p className="text-sm text-muted-foreground">{copy("accountHelp")}</p>
      {groups.length === 0 ? (
        <p className="text-sm">
          {copy("noAccounts")} <Link href="/providers">{copy("connect")}</Link>
        </p>
      ) : (
        <div className="flex items-stretch gap-3 [&>button]:h-auto">
          <select className={`${SELECT} flex-1`} id="sc-acc" onChange={(e) => setPicked(e.target.value)} value={picked}>
            <option value="">{copy("pickAccount")}</option>
            {groups.map((group) => (
              <optgroup key={group.provider} label={names(group.provider)}>
                {group.options.map((o) => (
                  <option disabled={!o.ready} key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
          <Button disabled={!picked || scan.isPending} onClick={() => scan.mutate()}>
            {scan.isPending ? copy("launching") : copy("scanAccount")}
          </Button>
        </div>
      )}
      {picked ? <DailyScan key={picked} target={picked} ws={ws} /> : null}
      {scan.isError ? <p className="text-sm text-destructive">{String(scan.error)}</p> : null}
      {scan.isSuccess ? <p className="text-sm" role="status">{copy("started")}</p> : null}
    </section>
  );
}

function CodeScan({ ws, onStarted }: { ws: string; onStarted: () => void }) {
  const copy = useTranslations("screens.scans");
  const { data: stacks } = useStacks();
  const [stackId, setStackId] = useState("");
  const scan = useMutation({ mutationFn: () => scansApi(ws).scanStack(Number(stackId)), onSuccess: onStarted });
  return (
    <section className="flex flex-col gap-2">
      <Label htmlFor="sc-stack">{copy("iac")}</Label>
      <p className="text-sm text-muted-foreground">{copy("iacHelp")}</p>
      <div className="flex items-stretch gap-3 [&>button]:h-auto">
        <select className={`${SELECT} flex-1`} id="sc-stack" onChange={(e) => setStackId(e.target.value)} value={stackId}>
          <option value="">{copy("pickStack")}</option>
          {(stacks ?? []).map((s) => (
            <option key={s.id} value={s.id}>
              {s.stack_name}
            </option>
          ))}
        </select>
        <Button disabled={!stackId || scan.isPending} onClick={() => scan.mutate()}>
          {scan.isPending ? copy("launching") : copy("scanIac")}
        </Button>
      </div>
      {scan.isError ? <p className="text-sm text-destructive">{String(scan.error)}</p> : null}
      {scan.isSuccess ? <p className="text-sm" role="status">{copy("started")}</p> : null}
    </section>
  );
}

/** Starts a scan of any connected cloud account, cluster or stack's code; points to the fix. */
export function LaunchScansCard() {
  const copy = useTranslations("screens.scans");
  const qc = useQueryClient();
  const ws = useWorkspaces().current?.slug ?? "";
  const started = () => void qc.invalidateQueries({ queryKey: ["scans"] });
  return (
    <Card className="flex flex-col gap-4 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">{copy("launch")}</h2>
      <div className="grid gap-6 lg:grid-cols-2">
        <AccountScan onStarted={started} ws={ws} />
        <CodeScan onStarted={started} ws={ws} />
      </div>
      <p className="border-t border-border pt-3 text-sm">
        <strong>{copy("fixTitle")}</strong> {copy("fixHelp")} <Link href="/policies">{copy("fixLink")}</Link>
      </p>
    </Card>
  );
}
