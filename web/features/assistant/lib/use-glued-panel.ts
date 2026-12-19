"use client";

import { useState } from "react";
import {
  besideBox,
  followLauncher,
  inRoom,
  panelAnchor,
  viewport,
  type Box,
  type Position,
  type Size,
} from "./drag-position";

type Launcher = { position: Position; moveTo: (next: Position) => Position };

const HIDDEN: Position = { right: 24, bottom: 24 };

const minus = (a: Position, b: Position) => ({
  right: a.right - b.right,
  bottom: a.bottom - b.bottom,
});

/**
 * Where the chat sits: glued to the assistant. On each opening it is placed by the launcher, or beside
 * a chart (and then the launcher moves to its corner); after that, moving either moves both.
 */
export function useGluedPanel(launcher: Launcher, size: Size, open: boolean, beside: Box | null) {
  const [offset, setOffset] = useState<Position | null>(null);
  const [placedFor, setPlacedFor] = useState<Box | null | undefined>(undefined);
  if (open && placedFor !== beside) {
    const view = viewport();
    const panel = beside
      ? besideBox(inRoom(beside), ...view, size)
      : panelAnchor(launcher.position, ...view, size);
    const landed = beside ? launcher.moveTo(panel) : launcher.position;
    setOffset(minus(panel, landed));
    setPlacedFor(beside);
  }
  if (!open) {
    if (placedFor !== undefined) setPlacedFor(undefined);
    return HIDDEN; // the panel is hidden (and on the server there is no window)
  }
  const view = viewport();
  return offset
    ? followLauncher(launcher.position, offset, view, size)
    : panelAnchor(launcher.position, ...view, size);
}
