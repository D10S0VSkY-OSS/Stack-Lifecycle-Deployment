"use client";

import { useEffect, useRef, useState, type RefObject } from "react";
import { gaze, moodOf, type Mood } from "./mood";

const TICK_MS = 1000;

/** the assistant's mood, plus eyes that follow the pointer (CSS variables, so no re-render). */
export function useMascotMood(
  launcher: RefObject<HTMLElement | null>,
  running: boolean,
  open: boolean,
  unread = 0,
): Mood {
  const [mood, setMood] = useState<Mood>("idle");
  const seen = useRef(0);
  const busySince = useRef<number | null>(null);

  useEffect(() => {
    busySince.current = running ? Date.now() : null;
    seen.current = Date.now();
  }, [running]);

  useEffect(() => {
    const tick = () => {
      const now = Date.now();
      const busyMs = busySince.current === null ? 0 : now - busySince.current;
      setMood(moodOf({ running, open, unread, busyMs, idleMs: now - seen.current }));
    };
    tick();
    const timer = setInterval(tick, TICK_MS);
    return () => clearInterval(timer);
  }, [running, open, unread]);

  useEffect(() => {
    let frame = 0;
    const look = (event: PointerEvent) => {
      seen.current = Date.now();
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        const element = launcher.current;
        if (!element) return;
        const box = element.getBoundingClientRect();
        const centre = { x: box.left + box.width / 2, y: box.top + box.height * 0.45 };
        const eyes = gaze(centre, { x: event.clientX, y: event.clientY });
        element.style.setProperty("--lx", eyes.x.toFixed(2));
        element.style.setProperty("--ly", eyes.y.toFixed(2));
      });
    };
    const wake = () => (seen.current = Date.now());
    window.addEventListener("pointermove", look, { passive: true });
    window.addEventListener("keydown", wake);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("pointermove", look);
      window.removeEventListener("keydown", wake);
    };
  }, [launcher]);

  return mood;
}
