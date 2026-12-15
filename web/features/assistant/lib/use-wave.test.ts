// @vitest-environment jsdom
import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Mood } from "./mood";
import { NUDGE_EVERY_MS, NUDGE_UNREAD_MS, WAVE_MS, useWave } from "./use-wave";

const start = { mood: "idle" as Mood, unread: 0 };

describe("useWave", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("says hello on arrival, then rests", () => {
    const { result } = renderHook(({ mood, unread }) => useWave(mood, unread), { initialProps: start });
    expect(result.current).toBe(true);
    act(() => vi.advanceTimersByTime(WAVE_MS));
    expect(result.current).toBe(false);
  });

  it("waves for a new notice and on waking, never asleep or busy", () => {
    const { result, rerender } = renderHook(({ mood, unread }) => useWave(mood, unread), {
      initialProps: start,
    });
    act(() => vi.advanceTimersByTime(WAVE_MS));
    rerender({ mood: "worried", unread: 1 });
    expect(result.current).toBe(true);
    act(() => vi.advanceTimersByTime(WAVE_MS));
    rerender({ mood: "sleeping", unread: 1 });
    act(() => vi.advanceTimersByTime(NUDGE_EVERY_MS));
    expect(result.current).toBe(false);
    rerender({ mood: "worried", unread: 1 });
    expect(result.current).toBe(true);
    rerender({ mood: "counting", unread: 1 });
    expect(result.current).toBe(false);
  });

  it("nudges now and then, more often with notices unread", () => {
    const { result, rerender } = renderHook(({ mood, unread }) => useWave(mood, unread), {
      initialProps: start,
    });
    act(() => vi.advanceTimersByTime(WAVE_MS));
    act(() => vi.advanceTimersByTime(NUDGE_EVERY_MS - WAVE_MS));
    expect(result.current).toBe(true);
    act(() => vi.advanceTimersByTime(WAVE_MS));
    rerender({ mood: "worried", unread: 2 });
    act(() => vi.advanceTimersByTime(WAVE_MS));
    act(() => vi.advanceTimersByTime(NUDGE_UNREAD_MS - WAVE_MS));
    expect(result.current).toBe(true);
  });
});
