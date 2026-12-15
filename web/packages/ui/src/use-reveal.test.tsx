// @vitest-environment jsdom
import { act, render } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DataTable } from "./index";

let fire: (visible: boolean) => void = () => {};
class FakeObserver {
  constructor(callback: (entries: { isIntersecting: boolean }[]) => void) {
    fire = (visible) => callback([{ isIntersecting: visible }]);
  }
  observe() {}
  disconnect() {}
}

const rows = (n: number) => Array.from({ length: n }, (_, i) => ({ id: i }));
const table = (n: number, more?: { hasMore: boolean; onEndReached: () => void }) => (
  <DataTable columns={[{ key: "id", header: "id" }]} data={rows(n)} getRowKey={(r) => r.id} {...more} />
);

describe("DataTable infinite scroll", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("shows rows in steps, then asks for the next page", () => {
    vi.stubGlobal("IntersectionObserver", FakeObserver);
    const onEndReached = vi.fn();
    const { container } = render(table(120, { hasMore: true, onEndReached }));
    const count = () => container.querySelectorAll("tbody tr").length;
    expect(count()).toBe(50);
    act(() => fire(true));
    expect(count()).toBe(100);
    act(() => fire(true));
    expect(count()).toBe(120);
    expect(onEndReached).not.toHaveBeenCalled();
    act(() => fire(true));
    expect(onEndReached).toHaveBeenCalledOnce();
  });

  it("shows every row where there is no observer", () => {
    vi.stubGlobal("IntersectionObserver", undefined);
    const { container } = render(table(120));
    expect(container.querySelectorAll("tbody tr")).toHaveLength(120);
  });
});
