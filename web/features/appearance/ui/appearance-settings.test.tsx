// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useEffect, type ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { BrandingStore } from "../lib/branding-store";
import { AppearanceDrawer } from "./appearance-drawer";
import { AppearanceProvider, useAppearance } from "./appearance-provider";

const look = { avatar: "blue" };
const updateLook = vi.fn(async (next: unknown) => next);
vi.mock("@/features/assistant/api", () => ({
  useAssistantApi: () => ({
    ready: true,
    getLook: async () => look,
    updateLook: (next: unknown) => updateLook(next),
  }),
}));

afterEach(() => {
  cleanup();
  localStorage.clear();
  updateLook.mockClear();
});

function fakeStore(canEdit: boolean, name = "Acme", loaded?: Promise<unknown>): BrandingStore {
  const stored = { branding: { preset: "kiboup" as const, name }, canEdit };
  return {
    load: vi.fn(() => (loaded ?? Promise.resolve()).then(() => stored)),
    save: vi.fn().mockResolvedValue(stored),
    uploadLogo: vi.fn().mockResolvedValue(stored),
    removeLogo: vi.fn().mockResolvedValue(stored),
  };
}

function Connect({ store }: { store: BrandingStore }) {
  const { connect } = useAppearance();
  useEffect(() => connect(store), [connect, store]);
  return null;
}

function Shell({ store, open = true, children }: { store: BrandingStore; open?: boolean; children?: ReactNode }) {
  return (
    <AppearanceProvider>
      <Connect store={store} />
      <AppearanceDrawer onClose={() => undefined} open={open} />
      {children}
    </AppearanceProvider>
  );
}

const client = () => new QueryClient({ defaultOptions: { queries: { retry: false } } });
const drawerFor = (store: BrandingStore, queries = client()) => {
  const view = render(<Shell store={store} />, {
    wrapper: ({ children }) => <QueryClientProvider client={queries}>{children}</QueryClientProvider>,
  });
  return { ...view, queries };
};

const controls = () =>
  screen.getByRole("radiogroup", { name: "Tema de la interfaz", hidden: true }).closest("fieldset")!;
const flavor = () => document.documentElement.dataset.flavor;

describe("AppearanceDrawer", () => {
  it("is read-only for the workspace branding, but the person's mascot stays theirs", async () => {
    const store = fakeStore(false);
    drawerFor(store);
    await waitFor(() => expect(store.load).toHaveBeenCalled());
    expect(controls().disabled).toBe(true);
    expect(screen.getByText(/Solo puede cambiarlo/)).toBeTruthy();
    const mint = screen.getByRole("radio", { name: "Menta con brote", hidden: true }) as HTMLInputElement;
    expect(mint.disabled).toBe(false);
  });

  it("paints a change at once and saves nothing until Guardar", async () => {
    const store = fakeStore(true);
    drawerFor(store);
    await waitFor(() => expect(controls().disabled).toBe(false));
    fireEvent.click(screen.getByRole("radio", { name: /Minimalista/, hidden: true }));
    await waitFor(() => expect(flavor()).toBe("minimal"));
    expect(store.save).not.toHaveBeenCalled();
    // A draft is painted, never remembered: a reload would show the saved theme.
    expect(localStorage.getItem("sld-appearance-boot")).toContain("kiboup");
    fireEvent.click(screen.getByRole("button", { name: "Guardar", hidden: true }));
    await waitFor(() => expect(store.save).toHaveBeenCalledWith(expect.objectContaining({ preset: "minimal" })));
  });

  it("closing without saving brings the saved theme and mascot back", async () => {
    const store = fakeStore(true);
    const { rerender, queries } = drawerFor(store);
    await waitFor(() => expect(controls().disabled).toBe(false));
    fireEvent.click(screen.getByRole("radio", { name: /Minimalista/, hidden: true }));
    fireEvent.click(screen.getByRole("radio", { name: "Menta con brote", hidden: true }));
    await waitFor(() => expect(flavor()).toBe("minimal"));
    expect(queries.getQueryData<typeof look>(["assistant-look"])?.avatar).toBe("mint");
    rerender(<Shell open={false} store={store} />);
    await waitFor(() => expect(flavor()).toBe("kiboup"));
    expect(queries.getQueryData<typeof look>(["assistant-look"])?.avatar).toBe("blue");
    expect(store.save).not.toHaveBeenCalled();
    expect(updateLook).not.toHaveBeenCalled();
  });

  it("saves the mascot for a read-only member too", async () => {
    drawerFor(fakeStore(false));
    await waitFor(() => screen.getByRole("radio", { name: "Estrella con bufanda", hidden: true }));
    fireEvent.click(screen.getByRole("radio", { name: "Estrella con bufanda", hidden: true }));
    fireEvent.click(screen.getByRole("button", { name: "Guardar", hidden: true }));
    await waitFor(() => expect(updateLook).toHaveBeenCalledWith(expect.objectContaining({ avatar: "purple" })));
  });

  it("refuses a save without a store instead of keeping it in the browser", async () => {
    let api: ReturnType<typeof useAppearance> | null = null;
    function Probe() {
      api = useAppearance();
      return null;
    }
    render(
      <AppearanceProvider>
        <Probe />
      </AppearanceProvider>,
    );
    expect(await api!.save({ preset: "minimal" })).toBe("readOnly");
  });
});
