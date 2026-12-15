"use client";

import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { PANEL, resized, viewport, type Size } from "./drag-position";

const SIZE_KEY = "sld:assistant:panel-size";
const KEY_PX = 32;
const ARROWS: Record<string, [number, number]> = {
  ArrowLeft: [-KEY_PX, 0],
  ArrowRight: [KEY_PX, 0],
  ArrowUp: [0, -KEY_PX],
  ArrowDown: [0, KEY_PX],
};

function stored(): Size {
  try {
    const raw = localStorage.getItem(SIZE_KEY);
    const size = raw ? (JSON.parse(raw) as Size) : PANEL;
    return resized(size, 0, 0, ...viewport());
  } catch {
    return PANEL;
  }
}

function remember(size: Size) {
  try {
    localStorage.setItem(SIZE_KEY, JSON.stringify(size));
  } catch {
    // private mode: the size lasts this page only
  }
}

/** The chat's size: the person drags the top-left grip (or uses arrows); kept per browser. */
export function usePanelSize() {
  const [size, setSize] = useState<Size>(PANEL);
  const drag = useRef<{ x: number; y: number; start: Size } | null>(null);
  useEffect(() => {
    const restore = () => setSize(stored());
    restore();
  }, []);
  const onPointerDown = (event: PointerEvent<HTMLElement>) => {
    event.currentTarget.setPointerCapture?.(event.pointerId);
    drag.current = { x: event.clientX, y: event.clientY, start: size };
  };
  const onPointerMove = (event: PointerEvent<HTMLElement>) => {
    const from = drag.current;
    if (!from) return;
    const [dx, dy] = [event.clientX - from.x, event.clientY - from.y];
    setSize(resized(from.start, dx, dy, ...viewport()));
  };
  const onPointerUp = () => {
    if (drag.current) remember(size);
    drag.current = null;
  };
  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    const step = ARROWS[event.key];
    if (!step) return;
    event.preventDefault();
    const next = resized(size, step[0], step[1], ...viewport());
    setSize(next);
    remember(next);
  };
  const onPointerCancel = onPointerUp;
  return {
    size,
    handlers: { onPointerDown, onPointerMove, onPointerUp, onPointerCancel, onKeyDown },
  };
}
