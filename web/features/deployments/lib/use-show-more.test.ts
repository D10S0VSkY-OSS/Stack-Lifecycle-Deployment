// @vitest-environment jsdom
import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useShowMore } from "./use-show-more";

type Fire = (entries: { isIntersecting: boolean }[]) => void;
const observers: Fire[] = [];

afterEach(() => {
  observers.length = 0;
  vi.unstubAllGlobals();
});

function stubObserver() {
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      constructor(fire: Fire) {
        observers.push(fire);
      }
      observe() {}
      disconnect() {}
    },
  );
}

describe("useShowMore", () => {
  it("shows the first page and grows by a page up to the total", () => {
    const { result } = renderHook(() => useShowMore(12));
    expect(result.current.visible).toBe(5);
    expect(result.current.hasMore).toBe(true);
    act(() => result.current.more());
    act(() => result.current.more());
    expect(result.current.visible).toBe(12);
    expect(result.current.hasMore).toBe(false);
  });

  it("never shows more than there is", () => {
    const { result } = renderHook(() => useShowMore(3));
    expect(result.current.visible).toBe(3);
    expect(result.current.hasMore).toBe(false);
  });

  it("loads the next page when the sentinel scrolls into view", () => {
    stubObserver();
    const { result } = renderHook(() => useShowMore(20));
    act(() => result.current.sentinelRef(document.createElement("li")));
    act(() => observers.at(-1)?.([{ isIntersecting: false }]));
    expect(result.current.visible).toBe(5);
    act(() => observers.at(-1)?.([{ isIntersecting: true }]));
    expect(result.current.visible).toBe(10);
  });
});
