"use client";

import { Button } from "@sld/ui";
import { Dialog } from "@sld/ui/dialog";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { runUiAction } from "@/features/assistant/lib/ui-actions";
import { useUiActionDeps } from "@/features/assistant/lib/use-ui-action-deps";
import { useLogsPanel } from "@/features/deploy-logs/ui/logs-context";
import { runDeploy, type RunKind } from "@/features/deployments/lib/run-deploy";
import { useTranslations } from "@/lib/i18n-client";
import type { Deployment, Stack } from "@/lib/sld";
import { listDeployments } from "@/features/deployments/lib/v2";
import { stacksApi } from "@/features/stacks/lib/stacks-v2";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { registerSldTools } from "../lib/bridge";

type Ask = { kind: RunKind; deploy: Deployment; answer: (ok: boolean) => void };

/** An in-page question only the person can answer: the agent never confirms for them. */
function useConfirmRun() {
  const [ask, setAsk] = useState<Ask | null>(null);
  const confirm = (kind: RunKind, deploy: Deployment) =>
    new Promise<boolean>((resolve) => setAsk({ kind, deploy, answer: resolve }));
  const settle = (ok: boolean) => (ask?.answer(ok), setAsk(null));
  return { ask, confirm, settle };
}

/** Registers the SLD page tools while mounted; renders only the confirmation dialog. */
export function WebMcpBridge() {
  const t = useTranslations("webmcp");
  const router = useRouter();
  const logs = useLogsPanel();
  const { ask, confirm, settle } = useConfirmRun();
  const ws = useWorkspaces().current?.slug ?? "";
  const actions = useUiActionDeps();
  const latest = useRef({ confirm, logs, actions });
  useEffect(() => {
    latest.current = { confirm, logs, actions };
  });
  useEffect(
    () =>
      registerSldTools({
        listDeployments: () => listDeployments(ws),
        listStacks: async (): Promise<Stack[]> =>
          (await stacksApi(ws).list()).map((s) => ({
            ...s,
            iac_type: s.iac_type ?? "",
            project_path: s.project_path ?? "",
          })),
        openDeployment: (id) => router.push(`/deploys/${id}`),
        showLogs: (d) => latest.current.logs?.show({ id: d.id, name: d.name }),
        uiAction: (action) => runUiAction(action, latest.current.actions),
        confirmRun: (kind, deploy) => latest.current.confirm(kind, deploy),
        run: runDeploy(ws),
      }),
    [router, ws],
  );
  if (!ask) return null;
  return (
    <Dialog open title={t("title")} closeLabel={t("cancel")} onClose={() => settle(false)}>
      <p>{t(ask.kind, { name: ask.deploy.name })}</p>
      <div style={{ display: "flex", gap: 8, justifyContent: "flex-end" }}>
        <Button variant="ghost" onClick={() => settle(false)}>
          {t("cancel")}
        </Button>
        <Button onClick={() => settle(true)}>{t("confirm")}</Button>
      </div>
    </Dialog>
  );
}
