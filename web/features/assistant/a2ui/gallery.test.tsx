// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import gallery from "./gallery.json";
import { A2uiSurface } from "../ui/tools/a2ui-surface";
import { CATALOG_ID, sldCatalog } from "./catalog";

afterEach(cleanup);
vi.setConfig({ testTimeout: 20_000 });
// jsdom has no canvas layout nor modal <dialog>: stand-ins for the chart and showModal.
vi.mock("@/features/analytics/ui/chart-body", () => ({ ChartBody: () => <p>{"chart drawn"}</p> }));
HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) {
  this.setAttribute("open", "");
};
HTMLDialogElement.prototype.close = function close(this: HTMLDialogElement) {
  this.removeAttribute("open");
};

const LOADED = { timeout: 10_000 };
type Part = { id: string; component: string; [key: string]: unknown };

/** What the API returns for a surface: the gallery as the agent drew it. */
function drawn(components: Part[], data: unknown = gallery.data) {
  const filled = components;
  const at = { surfaceId: "g1" };
  return JSON.stringify({
    title: gallery.title,
    messages: [
      { version: "1.0", createSurface: { ...at, catalogId: CATALOG_ID } },
      { version: "1.0", updateComponents: { ...at, components: filled } },
      { version: "1.0", updateDataModel: { ...at, path: "/", value: data } },
    ],
  });
}

function show(components: Part[] = gallery.components as Part[]) {
  const send = vi.fn();
  // Charts carry "Add to dashboard", which talks to the API through React Query.
  render(
    <QueryClientProvider client={new QueryClient()}>
      <A2uiSurface
        name="ui_surface"
        args="{}"
        result={{ text: drawn(components) }}
        running={false}
        send={send}
      />
    </QueryClientProvider>,
  );
  return send;
}

describe("the SLD catalog", () => {
  it("is exactly what the gallery uses (and the API allows)", () => {
    const used = new Set(gallery.components.map((part) => part.component));
    expect(new Set(sldCatalog.components.keys())).toEqual(used);
  });

  it("draws every component and sends the bound values", async () => {
    const send = show();
    expect(await screen.findByText("Despliegue de web-prod", {}, LOADED)).toBeTruthy();
    expect(screen.getByText("14")).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Gráfica" })).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Nombre"), { target: { value: "web-prod" } });
    expect(screen.getByLabelText("Notas").tagName).toBe("TEXTAREA");
    expect(screen.getByLabelText(/Instancias/)).toBeTruthy();
    expect(screen.getByLabelText("Inicio")).toBeTruthy();
    fireEvent.click(screen.getByRole("checkbox", { name: "Desarrollo" }));
    expect((screen.getByLabelText("Avisarme si falla") as HTMLInputElement).checked).toBe(true);
    expect(within(screen.getByRole("table")).getByText("db")).toBeTruthy();
    expect(screen.getByText("web-prod")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Abrir" }).getAttribute("href")).toBe("/deploys/42");
    expect(screen.getByText("Plan de web-prod")).toBeTruthy();
    expect(screen.getByText(/UnauthorizedOperation/)).toBeTruthy();
    fireEvent.click(screen.getByRole("tab", { name: "Gráfica" }));
    expect(await screen.findByText("chart drawn")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Ver entornos" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("prod")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "Lanzar" }));
    await waitFor(() => expect(send).toHaveBeenCalledTimes(1));
    expect(String(send.mock.calls[0]?.[0])).toContain(
      '"context":{"name":"web-prod","amount":3,"teams":["dev"],"alerts":true}',
    );
  });
});

const ROOT_WITH = (part: Record<string, unknown>): Part[] => [{ id: "root", ...part } as Part];

describe("a surface the renderer cannot trust", () => {
  it.each([
    ["a picker without options", { component: "ChoicePicker", label: "x" }],
    ["tabs without tabs", { component: "Tabs" }],
    ["a table without columns", { component: "DataTable", caption: "x", rows: [] }],
    ["a slider without max", { component: "Slider", label: "x" }],
  ])("falls back to the raw call for %s", async (_name, part) => {
    show(ROOT_WITH(part));
    expect(await screen.findByText(/ui_surface/, {}, LOADED)).toBeTruthy();
  });

  it("never opens a link: openUrl is not in the catalog", async () => {
    const open = vi.spyOn(window, "open").mockImplementation(() => null);
    const send = show([
      { id: "root", component: "Button", child: "label", action: openUrl() },
      { id: "label", component: "Text", text: "Abrir" },
    ]);
    fireEvent.click(await screen.findByRole("button", { name: "Abrir" }, LOADED));
    await new Promise((resolve) => setTimeout(resolve, 200));
    expect(open).not.toHaveBeenCalled();
    expect(send).not.toHaveBeenCalled();
  });
});

function openUrl() {
  return { functionCall: { call: "openUrl", args: { url: "https://example.com" } } };
}
