"use client";

import { useEffect, useRef, useState } from "react";
import type { Mood } from "./mood";

/** How long one wave lasts; matches the `wave` keyframes in kiboop.module.css. */
export const WAVE_MS = 2400;
/** Left alone and awake, the Kiboop waves now and then to say it is there. */
export const NUDGE_EVERY_MS = 4 * 60_000;
/** With notices unread it asks for attention more often. */
export const NUDGE_UNREAD_MS = 60_000;

/** When the Kiboop waves: on arrival, on a new notice, on waking up, and as a periodic nudge.
 * Never while asleep or busy replying. */
export function useWave(mood: Mood, unread: number): boolean {
  const [waving, setWaving] = useState(true); // a hello when it first shows up
  const before = useRef({ mood, unread });

  useEffect(() => {
    const woke = before.current.mood === "sleeping" && mood !== "sleeping";
    if (woke || unread > before.current.unread) setWaving(true);
    before.current = { mood, unread };
  }, [mood, unread]);

  useEffect(() => {
    if (!waving) return;
    const timer = setTimeout(() => setWaving(false), WAVE_MS);
    return () => clearTimeout(timer);
  }, [waving]);

  const resting = mood === "idle" || mood === "worried";
  useEffect(() => {
    if (!resting) return;
    const timer = setInterval(() => setWaving(true), unread > 0 ? NUDGE_UNREAD_MS : NUDGE_EVERY_MS);
    return () => clearInterval(timer);
  }, [resting, unread]);

  return waving && resting;
}
