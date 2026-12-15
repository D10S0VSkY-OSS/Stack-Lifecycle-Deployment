import { boardPath, panelPath } from "@/features/assistant/lib/app-routes";
import { HIGHLIGHT_TARGETS, type UiAction } from "@/features/assistant/lib/ui-actions";
import { CLOUDS, ENGINES } from "@/features/deployments/lib/kinds";
import { STAGES } from "@/features/deployments/lib/stage";
import type { ToolResult, WebTool } from "./bridge";

/** Runs one assistant UI action (the same dispatch table as the chat); false if refused. */
export type RunUiAction = (action: UiAction) => boolean;

const PANELS = ["logs", "outputs", "resources"] as const;
const text = (value: unknown): ToolResult => ({
  content: [{ type: "text", text: JSON.stringify(value) }],
});
const outcome = (ok: boolean) => text(ok ? { ok } : { ok, error: "refused" });
const oneOf = <T extends string>(list: readonly T[], value: unknown) =>
  list.find((item) => item === value);
const object = (properties: Record<string, unknown>, required: string[] = []) => ({
  type: "object",
  properties,
  required,
});
const string = (description: string, values?: readonly string[]) => ({
  type: "string",
  description,
  ...(values ? { enum: [...values] } : {}),
});

const LISTS: [string, readonly string[]][] = [
  ["status", STAGES],
  ["cloud", CLOUDS],
  ["engine", ENGINES],
];

function filter(run: RunUiAction, input: Record<string, unknown>) {
  if (LISTS.some(([key, list]) => input[key] && !oneOf(list, input[key]))) return outcome(false);
  const { status, environment, query: words, cloud, engine } = input;
  const query = { status, environment, query: words, cloud, engine };
  const clean = Object.fromEntries(Object.entries(query).map(([k, v]) => [k, v ? String(v) : ""]));
  return outcome(run({ action: "navigate", path: boardPath(clean) }));
}

function openPanel(run: RunUiAction, input: Record<string, unknown>) {
  const panel = oneOf(PANELS, input.panel);
  const id = Number(input.id);
  if (!panel || !Number.isInteger(id)) return outcome(false);
  return outcome(run({ action: "navigate", path: panelPath(id, panel) }));
}

/** The chat assistant's UI actions, offered to an in-browser agent too. */
export function uiTools(run: RunUiAction): WebTool[] {
  return [
    {
      name: "sld_navigate",
      description: "Open a page of the app, e.g. /deploys, /stacks/3 or /schedules",
      inputSchema: object({ path: string("An app path") }, ["path"]),
      execute: async (input) => outcome(run({ action: "navigate", path: input.path })),
    },
    {
      name: "sld_filter_deployments",
      description:
        "Show the deployments board filtered by status, environment, text, provider tab or engine",
      inputSchema: object({
        status: string("Board column", STAGES),
        environment: string("Exact environment"),
        query: string("Search words"),
        cloud: string("Provider tab", CLOUDS),
        engine: string("IaC engine", ENGINES),
      }),
      execute: async (input) => filter(run, input),
    },
    {
      name: "sld_open_panel",
      description: "Open a deployment with its logs, outputs or resources in view",
      inputSchema: object({ id: { type: "integer" }, panel: string("Panel", PANELS) }, ["id", "panel"]),
      execute: async (input) => openPanel(run, input),
    },
    {
      name: "sld_toggle_theme",
      description: "Switch between light and dark; no theme flips it",
      inputSchema: object({ theme: string("Theme", ["light", "dark"]) }),
      execute: async (input) => outcome(run({ action: "toggle_theme", theme: input.theme })),
    },
    {
      name: "sld_highlight",
      description: "Point at a button of the deployment page; the person clicks it",
      inputSchema: object({ target: string("Button", HIGHLIGHT_TARGETS) }, ["target"]),
      execute: async (input) => outcome(run({ action: "highlight", target: input.target })),
    },
  ];
}
