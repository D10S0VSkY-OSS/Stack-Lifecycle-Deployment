"use client";

import { CopyLogButton } from "@/features/shell/ui/copy-log-button";
import { CopyValue } from "@/features/shell/ui/copy-value";
import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { DataTable } from "@sld/ui";
import { JumpToBottom, useStickToBottom } from "@sld/ui/stick-to-bottom";
import { useTranslations } from "@/lib/i18n-client";
import { useDeployApi } from "../lib/use-deploy-api";
import type { StateResource } from "../types";

const TERMINAL =
  "max-h-[480px] overflow-auto rounded-xl bg-surface-terminal p-4 font-mono text-xs leading-relaxed text-terminal-text";

/** A titled section; technical output always renders in the dark terminal surface. */
export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h2 className="mb-2 text-sm font-semibold text-muted-foreground">{title}</h2>
      {children}
    </section>
  );
}

export function Terminal({ children }: { children: ReactNode }) {
  return <pre className={TERMINAL}>{children}</pre>;
}

/** The task log: stays on its last line while the run writes, unless the reader scrolls up. */
export function FollowedTerminal({ children, copy }: { children: ReactNode; copy?: string }) {
  const common = useTranslations("common");
  const stick = useStickToBottom<HTMLPreElement>();
  return (
    <div className="relative">
      <pre ref={stick.ref} onScroll={stick.onScroll} className={TERMINAL} tabIndex={0}>
        {children}
      </pre>
      <JumpToBottom visible={!stick.pinned} label={common("jumpToBottom")} onClick={() => stick.jumpToBottom()} />
      {copy ? (
        <CopyLogButton
          className="absolute right-5 top-3 bg-surface-terminal/90 text-terminal-text hover:bg-white/10"
          text={copy}
        />
      ) : null}
    </div>
  );
}

/** An output as people paste it: strings bare, anything else as JSON. */
const outputText = (out: unknown) => {
  const value = out && typeof out === "object" && "value" in out ? (out as { value: unknown }).value : out;
  return typeof value === "string" ? value : JSON.stringify(value);
};

export function OutputsPanel({ id }: { id: string }) {
  const deployApi = useDeployApi();
  const t = useTranslations("deploys.sections");
  const common = useTranslations("common");
  const q = useQuery({ queryKey: ["deploy-outputs", id], queryFn: () => deployApi.outputs(id) });
  return (
    <Section title={t("outputs")}>
      {q.isLoading || q.error ? (
        <Terminal>{q.isLoading ? common("loading") : q.error?.message}</Terminal>
      ) : (
        <DataTable<[string, unknown]>
          columns={[
            { key: "name", header: t("outputName"), render: ([name]) => <CopyValue value={name} /> },
            { key: "value", header: t("outputValue"), render: ([, out]) => <CopyValue value={outputText(out)} /> },
          ]}
          data={Object.entries(q.data ?? {})}
          emptyLabel={t("noOutputs")}
          getRowKey={([name]) => name}
        />
      )}
    </Section>
  );
}

export function ResourcesPanel({ id }: { id: string }) {
  const deployApi = useDeployApi();
  const t = useTranslations("deploys");
  const q = useQuery({ queryKey: ["deploy-resources", id], queryFn: () => deployApi.resources(id) });
  return (
    <Section title={t("sections.resources")}>
      {q.error ? <p className="text-sm text-destructive">{q.error.message}</p> : null}
      <DataTable<StateResource>
        columns={[
          { key: "address", header: t("resourceColumns.address"), render: (r) => <CopyValue value={r.address} /> },
          { key: "id", header: t("resourceColumns.id"), render: (r) => <CopyValue value={r.id} /> },
          { key: "provider", header: t("resourceColumns.provider") },
        ]}
        data={q.data}
        emptyLabel={q.isLoading ? "…" : t("sections.noResources")}
        getRowKey={(r, i) => `${r.address}-${String(i)}`}
      />
    </Section>
  );
}

export function GeneratedPanel({ taskId }: { taskId: string }) {
  const deployApi = useDeployApi();
  const t = useTranslations("deploys.sections");
  const q = useQuery({ queryKey: ["deploy-generated", taskId], queryFn: () => deployApi.generated(taskId) });
  const g = q.data;
  return (
    <Section title={t("generated")}>
      {g?.reconciled ? <p className="mb-2 text-sm">{t("reconciled", { detail: g.reconcile_detail })}</p> : null}
      <Terminal>{q.error ? q.error.message : g?.generated_config || t("noGenerated")}</Terminal>
    </Section>
  );
}
