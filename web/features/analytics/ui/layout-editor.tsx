"use client";

import ReactGridLayout, { type Layout, useContainerWidth } from "react-grid-layout";
import "react-grid-layout/css/styles.css";
import { useTranslations } from "@/lib/i18n-client";
import { useState, type KeyboardEvent } from "react";
import { type Box, COLUMNS, nudge } from "../lib/nudge";
import styles from "./dashboard.module.css";

type Item = { id: string; title: string; box: Box };
type Props = { items: Item[]; rowHeight: number; gap: number; onChange: (boxes: Box[]) => void };

const plain = (layout: Layout): Box[] => layout.map(({ i, x, y, w, h }) => ({ i, x, y, w, h }));

/** Loaded only while arranging: drag, resize, or arrows (Shift resizes) on a focused block. */
export default function LayoutEditor({ items, rowHeight, gap, onChange }: Props) {
  const t = useTranslations("analytics.layout");
  const { width, containerRef, mounted } = useContainerWidth();
  const [boxes, setBoxes] = useState<Box[]>(items.map((item) => item.box));
  const [said, setSaid] = useState("");
  const update = (next: Box[]) => (setBoxes(next), onChange(next));
  const onKey = (item: Item) => (event: KeyboardEvent) => {
    const next = nudge(boxes, item.id, event.key, event.shiftKey);
    if (!next) return;
    event.preventDefault();
    update(next);
    const box = next.find((b) => b.i === item.id);
    if (box) setSaid(t("moved", { title: item.title, ...box, x: box.x + 1, y: box.y + 1 }));
  };
  return (
    <div ref={containerRef}>
      <p id="layout-help" className={styles.help}>
        {t("help")}
      </p>
      {mounted && (
        <ReactGridLayout
          layout={boxes}
          width={width}
          gridConfig={{ cols: COLUMNS, rowHeight, margin: [gap, gap] }}
          onLayoutChange={(layout) => update(plain(layout))}
        >
          {items.map((item) => (
            <div key={item.id} className={styles.block}>
              <button
                type="button"
                className={styles.blockHandle}
                aria-describedby="layout-help"
                onKeyDown={onKey(item)}
              >
                {item.title}
              </button>
            </div>
          ))}
        </ReactGridLayout>
      )}
      <p aria-live="polite" className="sld-visually-hidden">
        {said}
      </p>
    </div>
  );
}
