// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CATALOG_ID } from "../../endpoints";
import { visibleText } from "../../lib/hidden-context";
import { A2uiSurface } from "./a2ui-surface";
import type { ToolProps } from "./tool-props";

afterEach(cleanup);

// The renderer loads lazily: under a full test run that can take a few seconds.
const LOADED = { timeout: 10_000 };

const COMPONENTS = [
  { id: "root", component: "Column", children: ["name", "size", "save"] },
  { id: "name", component: "TextField", label: "Name", value: { "@path": "/name" } },
  {
    id: "size",
    component: "ChoicePicker",
    label: "Size",
    options: [
      { label: "Small", value: "s" },
      { label: "Large", value: "l" },
    ],
    value: { "@path": "/size" },
  },
  {
    id: "save",
    component: "Button",
    child: "save_text",
    variant: "primary",
    action: {
      event: {
        name: "Create budget",
        context: { name: { "@path": "/name" }, size: { "@path": "/size" } },
      },
    },
  },
  { id: "save_text", component: "Text", text: "Create" },
];

function surface(components: unknown[] = COMPONENTS) {
  const at = { surfaceId: "s1" };
  return JSON.stringify({
    title: "New stack",
    messages: [
      { version: "1.0", createSurface: { ...at, catalogId: CATALOG_ID } },
      { version: "1.0", updateComponents: { ...at, components } },
      { version: "1.0", updateDataModel: { ...at, path: "/", value: { name: "ops", size: [] } } },
    ],
  });
}

function renderSurface(props: Partial<ToolProps> = {}) {
  const send = vi.fn();
  render(
    <A2uiSurface
      name="mcp__sld__ui_surface"
      args="{}"
      result={{ text: surface() }}
      running={false}
      send={send}
      {...props}
    />,
  );
  return send;
}

describe("A2uiSurface", () => {
  it("sends the action with the values the person entered, then locks the surface", async () => {
    const send = renderSurface();
    const name = await screen.findByLabelText("Name", {}, LOADED);
    fireEvent.change(name, { target: { value: "data team" } });
    fireEvent.click(screen.getByLabelText("Large"));
    fireEvent.click(screen.getByRole("button", { name: "Create" }));

    await waitFor(() => expect(send).toHaveBeenCalledTimes(1));
    const sent = String(send.mock.calls[0]?.[0]);
    expect(visibleText(sent)).toBe("Create budget");
    expect(sent).toContain('"context":{"name":"data team","size":["l"]}');
    await waitFor(() =>
      expect((screen.getByRole("button", { name: "Create" }) as HTMLButtonElement).disabled).toBe(
        true,
      ),
    );
    expect(screen.getByText("Hecho: Create budget")).toBeTruthy();
  });

  it("is locked when the person already answered in a later message", async () => {
    renderSurface({ followUp: "Create budget" });
    const button = (await screen.findByRole(
      "button",
      { name: "Create" },
      LOADED,
    )) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
  });

  it("falls back to the raw call when the renderer refuses a component", async () => {
    const remote = [{ id: "root", component: "Image", url: "https://tracker.example/p.png" }];
    renderSurface({ result: { text: surface(remote) } });
    await waitFor(() => expect(screen.queryByRole("img")).toBeNull());
    expect(await screen.findByText(/ui_surface/, {}, LOADED)).toBeTruthy();
  });
});
