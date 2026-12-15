// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { sld } from "@/lib/sld";
import { ModelConnectionCard } from "./model-connection-card";
import { RunError } from "./run-error";

vi.mock("@/lib/sld", () => ({ sld: vi.fn() }));
vi.mock("@/features/workspaces/lib/use-workspaces", () => ({
  useWorkspaces: () => ({ current: { slug: "acme" } }),
}));
const api = vi.mocked(sld);
const PATH = "/api/v2/workspaces/acme/assistant/connection";
const NONE = { configured: false, kind: null, model: null, base_url: null, updated_at: null };
const GATEWAY = {
  configured: true,
  kind: "anthropic_gateway",
  model: "gpt-5.5",
  base_url: "https://llm.example.com",
  updated_at: "2026-12-15T10:00:00Z",
};

/** Answers reads with `stored` and echoes a write like the API: without its secret. */
function answering(stored: object) {
  api.mockImplementation((_path, init) =>
    Promise.resolve(init?.method === "PUT" ? { ...GATEWAY, ...stored, configured: true, kind: "anthropic_api" } : stored),
  );
}
const card = () =>
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <ModelConnectionCard />
    </QueryClientProvider>,
  );
const written = () => api.mock.calls.filter(([, init]) => init?.method === "PUT").map(([path, init]) => [path, JSON.parse(String(init?.body))]);
const type = (label: string | RegExp, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });

beforeEach(() => api.mockReset());
afterEach(cleanup);

it("connects a first model and leaves no trace of the secret on screen", async () => {
  answering(NONE);
  const { container } = card();
  const connect = await screen.findByRole("button", { name: "Conectar" });
  expect(connect).toHaveProperty("disabled", true);
  expect(screen.getByText("claude setup-token")).toBeTruthy();
  type("Token", "sk-secret");
  fireEvent.click(connect);
  await screen.findByText(/Modelo conectado/);
  expect(written()).toEqual([
    [PATH, { kind: "claude_subscription", secret: "sk-secret", model: null, base_url: null }],
  ]);
  expect(container.innerHTML).not.toContain("sk-secret");
});

it("changes the model without the secret, but a new URL asks for it", async () => {
  answering(GATEWAY);
  card();
  fireEvent.click(await screen.findByRole("button", { name: "Cambiar" }));
  const connect = screen.getByRole("button", { name: "Conectar" });
  type("URL de la pasarela", "https://other.example.com");
  expect(connect).toHaveProperty("disabled", true);
  type("URL de la pasarela", GATEWAY.base_url);
  type("Modelo", "claude-sonnet");
  fireEvent.click(connect);
  await waitFor(() => expect(written()).toHaveLength(1));
  expect(written()[0][1]).toEqual({
    kind: "anthropic_gateway",
    model: "claude-sonnet",
    base_url: GATEWAY.base_url,
  });
});

it("disconnects only after confirming", async () => {
  answering(GATEWAY);
  card();
  fireEvent.click(await screen.findByRole("button", { name: "Desconectar" }));
  expect(api.mock.calls.some(([, init]) => init?.method === "DELETE")).toBe(false);
  const confirm = screen.getAllByRole("button", { name: "Desconectar", hidden: true }).at(-1);
  fireEvent.click(confirm as HTMLElement);
  await waitFor(() => expect(api).toHaveBeenCalledWith(PATH, { method: "DELETE" }));
});

it("links a failed run to the connection only when the person can fix it there", () => {
  const { rerender } = render(<RunError code="MODEL_NOT_CONNECTED" />);
  expect(screen.getByRole("link").getAttribute("href")).toBe("/account#model");
  rerender(<RunError code="ASSISTANT_FAILED" />);
  expect(screen.queryByRole("link")).toBeNull();
});
