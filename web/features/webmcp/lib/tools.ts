import type { RunKind } from "@/features/deployments/lib/run-deploy";
import type { Deployment, Stack } from "@/lib/sld";
import type { ToolResult, WebTool } from "./bridge";
import { uiTools, type RunUiAction } from "./ui-tools";

export type BridgeDeps = {
  listDeployments: () => Promise<Deployment[]>;
  listStacks: () => Promise<Stack[]>;
  openDeployment: (id: number) => void;
  showLogs: (deploy: Deployment) => void;
  /** Navigation, filters, panels, theme and highlights, as the chat assistant runs them. */
  uiAction: RunUiAction;
  /** Asks the person in the page; only their click lets a run go ahead. */
  confirmRun: (kind: RunKind, deploy: Deployment) => Promise<boolean>;
  run: (kind: RunKind, id: number) => Promise<unknown>;
};

const text = (value: unknown): ToolResult => ({
  content: [{ type: "text", text: JSON.stringify(value) }],
});
const read = { readOnlyHint: true };
const ID = { id: { type: "integer", description: "Deployment id" } };
const contains = (value: unknown, query: string) =>
  String(value ?? "")
    .toLowerCase()
    .includes(query.toLowerCase());

/** A short line per deployment: what an agent needs to pick one. */
const summary = (d: Deployment) => ({
  id: d.id,
  name: d.name,
  stack: d.stack_name,
  environment: d.environment,
  squad: d.squad,
  action: d.action,
  updated_at: d.updated_at ?? d.created_at,
});

async function findDeployment(deps: BridgeDeps, input: Record<string, unknown>) {
  const id = Number(input.id);
  return (await deps.listDeployments()).find((d) => d.id === id) ?? null;
}

async function listDeployments(deps: BridgeDeps, input: Record<string, unknown>) {
  const query = String(input.query ?? "");
  const rows = (await deps.listDeployments()).filter((d) =>
    [d.name, d.stack_name, d.environment, d.squad].some((v) => contains(v, query)),
  );
  return text(rows.slice(0, 50).map(summary));
}

async function listStacks(deps: BridgeDeps, input: Record<string, unknown>) {
  const query = String(input.query ?? "");
  const rows = (await deps.listStacks()).filter((s) =>
    [s.stack_name, s.git_repo, s.iac_type, s.description].some((v) => contains(v, query)),
  );
  const pick = ({ id, stack_name, iac_type, branch }: Stack) => ({
    id,
    stack_name,
    iac_type,
    branch,
  });
  return text(rows.slice(0, 50).map(pick));
}

async function openDeployment(deps: BridgeDeps, input: Record<string, unknown>, logs: boolean) {
  const deploy = await findDeployment(deps, input);
  if (!deploy) return text({ ok: false, error: "unknown deployment" });
  if (logs) deps.showLogs(deploy);
  else deps.openDeployment(deploy.id);
  return text({ ok: true, id: deploy.id });
}

async function runTool(deps: BridgeDeps, input: Record<string, unknown>) {
  const kind = input.kind === "plan" || input.kind === "apply" ? input.kind : null;
  const deploy = await findDeployment(deps, input);
  if (!kind || !deploy) return text({ ok: false, error: "unknown deployment or kind" });
  const confirmed = await deps.confirmRun(kind, deploy);
  if (!confirmed) return text({ ok: false, error: "declined by the person" });
  return text({ ok: true, kind, id: deploy.id, task: await deps.run(kind, deploy.id) });
}

const object = (properties: Record<string, unknown>, required: string[] = []) => ({
  type: "object",
  properties,
  required,
});
const BY_TEXT = object({ query: { type: "string" } });
const BY_ID = object(ID, ["id"]);
const RUN = object({ ...ID, kind: { type: "string", enum: ["plan", "apply"] } }, ["id", "kind"]);

export function sldTools(deps: BridgeDeps): WebTool[] {
  return [
    {
      name: "sld_list_deployments",
      description: "Deployments visible to the person, filtered by a text query",
      inputSchema: BY_TEXT,
      annotations: read,
      execute: (input) => listDeployments(deps, input),
    },
    {
      name: "sld_list_stacks",
      description: "Stacks (Terraform/IaC repositories), filtered by a text query",
      inputSchema: BY_TEXT,
      annotations: read,
      execute: (input) => listStacks(deps, input),
    },
    {
      name: "sld_open_deployment",
      description: "Open a deployment's page",
      inputSchema: BY_ID,
      execute: (input) => openDeployment(deps, input, false),
    },
    {
      name: "sld_show_logs",
      description: "Stream a deployment's live log in the side panel",
      inputSchema: BY_ID,
      execute: (input) => openDeployment(deps, input, true),
    },
    {
      name: "sld_run_deployment",
      description: "Re-run plan, or plan + apply, of a deployment; the person confirms in the page",
      inputSchema: RUN,
      execute: (input) => runTool(deps, input),
    },
    ...uiTools(deps.uiAction),
  ];
}
