// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { WorkflowDef } from "../../types";
import { WorkflowList } from "./workflow-list";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock("@/features/workspaces/lib/use-workspaces", () => ({
  useWorkspaces: () => ({ current: { slug: "demo" } }),
}));

let writes = true;
vi.mock("@/features/workspaces/lib/use-permissions", () => ({
  usePermissions: () => () => writes,
}));

afterEach(() => (cleanup(), (writes = true)));

const flow = (id: number, name: string, squad: string): WorkflowDef => ({
  id,
  name,
  squad,
  description: null,
  definition: { environments: { a: {} } },
});

const renderList = (workflows: WorkflowDef[], onImport = vi.fn()) =>
  render(
    <QueryClientProvider client={new QueryClient()}>
      <WorkflowList
        onImport={onImport}
        projectNames={new Map([["platform", "Platform"]])}
        runs={[]}
        workflows={workflows}
      />
    </QueryClientProvider>,
  );

describe("WorkflowList", () => {
  it("explains an empty workspace and offers both ways to start", () => {
    const onImport = vi.fn();
    renderList([], onImport);
    expect(screen.getByText("Aún no tienes workflows")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Nuevo workflow" }).getAttribute("href")).toBe(
      "/workflows/new",
    );
    fireEvent.click(screen.getByRole("button", { name: "Importar" }));
    expect(onImport).toHaveBeenCalledOnce();
    expect(screen.queryByRole("searchbox")).toBeNull();
  });

  it("offers no way to start to someone who may only read", () => {
    writes = false;
    renderList([]);
    expect(screen.queryByRole("link", { name: "Nuevo workflow" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Importar" })).toBeNull();
  });

  it("filters by text and project, then clears back to every card", () => {
    renderList([flow(1, "Promote API", "platform"), flow(2, "Blue green", "web")]);
    expect(screen.getAllByRole("article")).toHaveLength(2);
    fireEvent.change(screen.getByRole("combobox", { name: "Filtrar por proyecto" }), {
      target: { value: "platform" },
    });
    expect(screen.getAllByRole("article")).toHaveLength(1);
    expect(screen.getByText("Proyecto: Platform")).toBeTruthy();
    fireEvent.change(screen.getByRole("searchbox", { name: "Buscar workflows" }), {
      target: { value: "blue" },
    });
    expect(screen.getByText("Ningún workflow coincide")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Quitar filtros" }));
    expect(screen.getAllByRole("article")).toHaveLength(2);
  });
});
