import { describe, expect, it } from "vitest";
import { A2uiSurface } from "./a2ui-surface";
import { AskChoice } from "./ask-choice";
import { ProposeChart } from "./propose-chart";
import { bareToolName, rendererFor } from "./registry";
import { UiActionCard } from "./ui-action";

describe("tool renderers", () => {
  it("strips the MCP server prefix before dispatch", () => {
    expect(bareToolName("mcp__sld__ui_ask_choice")).toBe("ui_ask_choice");
    expect(rendererFor("mcp__sld__ui_ask_choice")).toBe(AskChoice);
    expect(rendererFor("ui_propose_chart")).toBe(ProposeChart);
    expect(rendererFor("mcp__sld__ui_surface")).toBe(A2uiSurface);
    expect(rendererFor("mcp__sld__ui_navigate")).toBe(UiActionCard);
    expect(rendererFor("ui_toggle_theme")).toBe(UiActionCard);
  });

  it("shows nothing for data lookups and other servers' tools", () => {
    expect(rendererFor("sld_deployments_list")).toBeNull();
    expect(rendererFor("mcp__other__ui_ask_choice")).toBeNull();
  });
});
