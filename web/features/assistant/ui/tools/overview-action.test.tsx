// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ToolProps } from "./tool-props";

const save = vi.fn();
const push = vi.fn();
vi.mock("@/features/analytics/ui/use-overview-editor", () => ({ useOverviewEditor: () => save }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

const { OverviewActionCard } = await import("./overview-action");

const REMOVE = { action: "overview_remove_chart", chart: "c1", title: "Coste" };
const COLOR = { action: "overview_color_chart", chart: "c1", title: "Runs", color: "success" };

function show(payload: object, live = true) {
  const props: ToolProps = {
    name: "ui_overview_x",
    args: "{}",
    result: { text: JSON.stringify(payload) },
    running: false,
    send: vi.fn(),
    claimLive: vi.fn(() => live),
  };
  return render(<OverviewActionCard {...props} />);
}

beforeEach(() => save.mockReset());
afterEach(cleanup);

describe("OverviewActionCard", () => {
  it("never removes a chart without the person's click", async () => {
    show(REMOVE);
    await screen.findByRole("button", { name: "Aplicar" });
    expect(save).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(save).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Aplicar" })).toBeNull();
  });

  it("removes once Apply is clicked", async () => {
    save.mockResolvedValue(vi.fn());
    show(REMOVE);
    fireEvent.click(await screen.findByRole("button", { name: "Aplicar" }));
    await waitFor(() => expect(save).toHaveBeenCalledWith({ kind: "remove", chart: "c1" }));
  });

  it("applies a recolour at once and undoes it with one click", async () => {
    const undo = vi.fn(() => Promise.resolve());
    save.mockResolvedValue(undo);
    show(COLOR);
    await waitFor(() =>
      expect(save).toHaveBeenCalledWith({ kind: "color", chart: "c1", color: "success" }),
    );
    fireEvent.click(await screen.findByRole("button", { name: "Deshacer" }));
    await waitFor(() => expect(undo).toHaveBeenCalledOnce());
  });

  it("does nothing on a history replay", () => {
    show(COLOR, false);
    show(REMOVE, false);
    expect(save).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Aplicar" })).toBeNull();
  });
});
