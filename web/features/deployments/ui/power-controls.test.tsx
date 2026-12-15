// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Deployment } from "@/lib/sld";
import type { DeployAction } from "../lib/use-deploy-action";
import { PowerControls } from "./power-controls";

let resources: { address: string; type: string; id: string; effect: string }[] = [];
vi.mock("@/features/workspaces/lib/use-workspaces", () => ({ useWorkspaces: () => ({ current: { slug: "w" } }) }));
vi.mock("../lib/runs-api", () => ({
  deployRuns: () => ({ powerPlan: async () => ({ resources }), run: vi.fn() }),
}));

afterEach(cleanup);

const show = () =>
  render(
    <QueryClientProvider client={new QueryClient()}>
      <PowerControls action={{ pending: null, run: vi.fn() } as unknown as DeployAction} busy={false} deploy={{ id: 1, name: "d" } as Deployment} />
    </QueryClientProvider>,
  );

it("shows nothing when no resource can be powered", async () => {
  resources = [{ address: "google_compute_network.vpc", type: "google_compute_network", id: "x", effect: "unsupported" }];
  show();
  await new Promise((r) => setTimeout(r, 30));
  expect(screen.queryAllByRole("button")).toHaveLength(0);
});

it("offers power off and on when something can be stopped", async () => {
  resources = [{ address: "aws_instance.web", type: "aws_instance", id: "i-1", effect: "stop" }];
  show();
  await waitFor(() => expect(screen.getAllByRole("button")).toHaveLength(2));
});
