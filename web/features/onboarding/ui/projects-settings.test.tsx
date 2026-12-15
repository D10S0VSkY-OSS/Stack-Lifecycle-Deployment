// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ProjectsSettings } from "./projects-settings";

let allowed = true;
vi.mock("@/features/workspaces/lib/use-workspaces", () => ({
  useWorkspaces: () => ({ current: { slug: "default" } }),
}));
vi.mock("@/features/workspaces/lib/use-permissions", () => ({
  usePermissions: () => () => allowed,
}));

const PROJECTS = { items: [{ id: "p1", slug: "demo", name: "demo-gcp" }] };
const ENVS = {
  items: [
    { id: "e1", slug: "dev", name: "dev", project_id: null },
    { id: "e2", slug: "qa", name: "qa", project_id: "p1" },
  ],
};
let posts: { url: string; body: unknown }[] = [];
let envStatus = 201;

beforeEach(() => {
  allowed = true;
  posts = [];
  envStatus = 201;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      if (init?.method === "POST") {
        posts.push({ url, body: JSON.parse(String(init.body)) });
        const status = url.endsWith("/environments") ? envStatus : 201;
        return new Response(JSON.stringify(status === 409 ? { detail: "exists" } : {}), { status });
      }
      const page = url.includes("/projects") ? PROJECTS : ENVS;
      return new Response(JSON.stringify(page), { status: 200 });
    }),
  );
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const show = () =>
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <ProjectsSettings />
    </QueryClientProvider>,
  );

it("lists projects with their own environments and the shared ones", async () => {
  show();
  expect((await screen.findAllByText("demo-gcp")).length).toBeGreaterThan(0);
  const list = within(screen.getByRole("heading", { name: /entornos|environments/i, level: 2 }).parentElement!);
  expect(list.getByText("qa")).toBeTruthy();
  expect(list.getByText("dev")).toBeTruthy();
});

it("adds an environment for one project", async () => {
  show();
  await screen.findAllByText("demo-gcp");
  fireEvent.change(screen.getByLabelText(/entorno|environment/i, { selector: "#new-env-name" }), {
    target: { value: "Staging" },
  });
  fireEvent.change(screen.getByRole("combobox"), { target: { value: "p1" } });
  fireEvent.submit(screen.getByLabelText(/entorno|environment/i, { selector: "#new-env-name" }).closest("form")!);
  await waitFor(() => expect(posts).toHaveLength(1));
  expect(posts[0].url).toMatch(/\/environments$/);
  expect(posts[0].body).toEqual({ name: "staging", project: "p1" });
});

it("says so when the environment already exists", async () => {
  envStatus = 409;
  show();
  await screen.findAllByText("demo-gcp");
  const input = screen.getByLabelText(/entorno|environment/i, { selector: "#new-env-name" });
  fireEvent.change(input, { target: { value: "dev" } });
  fireEvent.submit(input.closest("form")!);
  expect((await screen.findByRole("alert")).textContent).toMatch(/existe|exists/i);
});

it("hides the environment form without environments:write", async () => {
  allowed = false;
  show();
  await screen.findAllByText("demo-gcp");
  expect(document.querySelector("#new-env-name")).toBeNull();
});

it("deletes a project after confirming, and says when it is still in use", async () => {
  const calls: string[] = [];
  const base = globalThis.fetch;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      if (init?.method === "DELETE") {
        calls.push(url);
        return new Response(JSON.stringify({ detail: "in use" }), { status: 409 });
      }
      return base(url, init);
    }),
  );
  show();
  await screen.findAllByText("demo-gcp");
  fireEvent.click(screen.getAllByRole("button", { name: /demo-gcp/ })[0]);
  fireEvent.click(await screen.findByRole("button", { name: /^(borrar|delete)$/i, hidden: true }));
  await waitFor(() => expect(calls).toEqual([expect.stringMatching(/\/projects\/p1$/)]));
  expect((await screen.findByRole("alert")).textContent).toMatch(/usa|uses/i);
});
