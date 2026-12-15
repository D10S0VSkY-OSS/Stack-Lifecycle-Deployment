// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AskChoice } from "./ask-choice";
import type { ToolProps } from "./tool-props";

afterEach(cleanup);

const result = { text: JSON.stringify({ question: "Which period?", options: ["May", "June"] }) };

function renderChoice(props: Partial<ToolProps> = {}) {
  const send = vi.fn();
  render(
    <AskChoice
      name="mcp__sld__ui_ask_choice"
      args="{}"
      result={result}
      running={false}
      send={send}
      {...props}
    />,
  );
  return send;
}

describe("AskChoice", () => {
  it("sends the option as the next message and then locks the choice", () => {
    const send = renderChoice();
    fireEvent.click(screen.getByRole("button", { name: "June" }));
    expect(send).toHaveBeenCalledWith("June");
    expect(screen.getByRole("button", { name: "June" }).getAttribute("aria-pressed")).toBe("true");
    expect((screen.getByRole("button", { name: "May" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("renders already answered when a later user message exists", () => {
    const send = renderChoice({ followUp: "May" });
    const may = screen.getByRole("button", { name: "May" }) as HTMLButtonElement;
    expect(may.disabled).toBe(true);
    expect(may.getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(may);
    expect(send).not.toHaveBeenCalled();
  });
});
