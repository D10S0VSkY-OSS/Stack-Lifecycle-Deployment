/**
 * Every backend fact the agentic web relies on, in one place: API paths (served through
 * the cookie BFF), the tool names the agent streams and the A2UI catalog id. The backend
 * contract lives in `docs/assistant-contract.md`; change both together.
 */
import { pathKey } from "@/lib/path-id";

const id = (value: string) => pathKey(value);

/** The assistant of one workspace in /api/v2 (the run, notices, look and history). */
export function assistantPaths(ws: string) {
  const base = `/api/v2/workspaces/${id(ws)}/assistant`;
  return {
    /** AG-UI run (POST, SSE); the browser calls `/api/assistant`, which forwards here. */
    agui: `${base}/agui`,
    stop: (runId: string) => `${base}/runs/${id(runId)}/stop`,
    notices: `${base}/notices`,
    noticesUnread: `${base}/notices/unread`,
    noticeState: (noticeId: string) => `${base}/notices/${id(noticeId)}/state`,
    look: `${base}/look`,
    connection: `${base}/connection`,
    conversations: `${base}/conversations`,
    conversation: (conversationId: string) => `${base}/conversations/${id(conversationId)}`,
  };
}

/** The runtime may report MCP tools with their server prefix; the web knows bare names. */
export const TOOL_PREFIX = "mcp__sld__";
/** Same id the API stamps on every surface the agent draws. */
export const CATALOG_ID = "sld/assistant/v1";
/** Separates what the person typed from context only the agent reads. */
export const CONTEXT_MARKER = "\n\n<!-- sld:context -->\n";

/** Bare names of the tools the web draws (the backend strips `mcp__sld__`). */
export const TOOLS = {
  askChoice: "ui_ask_choice",
  proposeChart: "ui_propose_chart",
  surface: "ui_surface",
  proposeStack: "ui_propose_stack",
  navigate: "ui_navigate",
  openDeployment: "ui_open_deployment",
  filterDeployments: "ui_filter_deployments",
  openPanel: "ui_open_panel",
  toggleTheme: "ui_toggle_theme",
  highlight: "ui_highlight",
  overviewAdd: "ui_overview_add_chart",
  overviewRemove: "ui_overview_remove_chart",
  overviewMove: "ui_overview_move_chart",
  overviewColor: "ui_overview_color_chart",
} as const;
