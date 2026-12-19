"use client";

import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import {
  insideWindow,
  KEY_STEP,
  stretchFor,
  viewport,
  type Position,
  type Stretch,
} from "./drag-position";

const POSITION_KEY = "sld:assistant:position";
const DRAG_PX = 6;
const START: Position = { right: 24, bottom: 24 };
const STILL: Stretch = { x: 0, y: 0 };

function stored(): Position {
  if (typeof window === "undefined") return START;
  try {
    const raw = localStorage.getItem(POSITION_KEY);
    const position = raw ? (JSON.parse(raw) as Position) : START;
    return insideWindow(position, ...viewport());
  } catch {
    return START;
  }
}

function remember(position: Position) {
  try {
    localStorage.setItem(POSITION_KEY, JSON.stringify(position));
  } catch {
    // private mode: the place lasts this page only
  }
}

type Drag = { x: number; y: number; lastX: number; lastY: number; start: Position; moved: boolean };

/** The launcher's place: read after mount (no storage on the server), kept on screen on resize. */
function useStoredPosition() {
  const [position, setPosition] = useState<Position>(START);
  useEffect(() => {
    const keepInside = () => setPosition(stored());
    keepInside();
    window.addEventListener("resize", keepInside);
    // Collapsing or widening the sidebar changes the room too.
    const sidebar = document.querySelector(".sld-sidebar");
    const watch = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(keepInside);
    if (sidebar) watch?.observe(sidebar);
    return () => {
      window.removeEventListener("resize", keepInside);
      watch?.disconnect();
    };
  }, []);
  const moveTo = (next: Position) => {
    const inside = insideWindow(next, ...viewport());
    setPosition(inside);
    return inside;
  };
  return { position, moveTo };
}

/**
 * A launcher the person drags around (pointer or arrow keys) that remembers its place in this
 * browser and stretches with the speed of the drag. A press that does not move is a click.
 */
export function useDragPosition() {
  const { position, moveTo } = useStoredPosition();
  const [stretch, setStretch] = useState<Stretch>(STILL);
  const drag = useRef<Drag | null>(null);
  const justDragged = useRef(false);

  const onPointerDown = (event: PointerEvent<HTMLElement>) => {
    event.currentTarget.setPointerCapture?.(event.pointerId);
    const { clientX: x, clientY: y } = event;
    drag.current = { x, y, lastX: x, lastY: y, start: position, moved: false };
  };
  const onPointerMove = (event: PointerEvent<HTMLElement>) => {
    const current = drag.current;
    if (!current) return;
    const dx = event.clientX - current.x;
    const dy = event.clientY - current.y;
    if (Math.abs(dx) + Math.abs(dy) > DRAG_PX) current.moved = true;
    if (!current.moved) return;
    setStretch(stretchFor(event.clientX - current.lastX, event.clientY - current.lastY));
    current.lastX = event.clientX;
    current.lastY = event.clientY;
    moveTo({ right: current.start.right - dx, bottom: current.start.bottom - dy });
  };
  const onPointerUp = () => {
    justDragged.current = drag.current?.moved ?? false;
    drag.current = null;
    setStretch(STILL); // the spring transition makes it wobble back
    if (justDragged.current) remember(position);
  };
  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    const step = KEY_STEP[event.key];
    if (!step) return;
    event.preventDefault();
    remember(moveTo({ right: position.right + step.right, bottom: position.bottom + step.bottom }));
  };
  /** True once after a drag: the click that ends a drag must not open the chat. */
  const consumeDrag = () => {
    const dragged = justDragged.current;
    justDragged.current = false;
    return dragged;
  };

  const onPointerCancel = onPointerUp; // a touch taken by the browser ends the drag too
  const handlers = { onPointerDown, onPointerMove, onPointerUp, onPointerCancel, onKeyDown };
  return { position, moveTo, stretch, consumeDrag, handlers };
}
