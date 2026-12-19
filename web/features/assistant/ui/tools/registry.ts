import type { ComponentType } from "react";
import { TOOL_PREFIX, TOOLS } from "../../endpoints";
import { A2uiSurface } from "./a2ui-surface";
import { AskChoice } from "./ask-choice";
import { ProposeChart } from "./propose-chart";
import { ProposeStack } from "./propose-stack";
import type { ToolProps } from "./tool-props";
import { OverviewActionCard } from "./overview-action";
import { UiActionCard } from "./ui-action";

/** The runtime may report MCP tools with their server prefix; the web knows bare names. */
export function bareToolName(name: string): string {
  return name.startsWith(TOOL_PREFIX) ? name.slice(TOOL_PREFIX.length) : name;
}

const RENDERERS: Record<string, ComponentType<ToolProps>> = {
  [TOOLS.askChoice]: AskChoice,
  [TOOLS.proposeChart]: ProposeChart,
  [TOOLS.surface]: A2uiSurface,
  [TOOLS.proposeStack]: ProposeStack,
  [TOOLS.navigate]: UiActionCard,
  [TOOLS.openDeployment]: UiActionCard,
  [TOOLS.filterDeployments]: UiActionCard,
  [TOOLS.openPanel]: UiActionCard,
  [TOOLS.toggleTheme]: UiActionCard,
  [TOOLS.highlight]: UiActionCard,
  [TOOLS.overviewAdd]: OverviewActionCard,
  [TOOLS.overviewRemove]: OverviewActionCard,
  [TOOLS.overviewMove]: OverviewActionCard,
  [TOOLS.overviewColor]: OverviewActionCard,
};

/** Only tools that draw something have a renderer; data lookups stay out of the chat. */
export function rendererFor(name: string): ComponentType<ToolProps> | null {
  return RENDERERS[bareToolName(name)] ?? null;
}
