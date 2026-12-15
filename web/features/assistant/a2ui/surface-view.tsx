"use client";

import { A2uiSurface } from "@a2ui/react";
import { MessageProcessor } from "@a2ui/web_core";
import { useEffect, useState } from "react";
import { sldCatalog } from "./catalog";
import { SurfaceLocked } from "./inputs";
import styles from "./a2ui.module.css";

/** What the person did, as A2UI 1.0 sends it back: the action and its resolved context. */
export type SurfaceAction = {
  name: string;
  surfaceId: string;
  sourceComponentId: string;
  context: Record<string, unknown>;
};

type Props = {
  messages: unknown[];
  locked: boolean;
  onAction: (action: SurfaceAction) => void;
  onBroken: () => void;
};

type Layout = { updateComponents?: { components?: { component?: unknown }[] } };

/** True when every component is in the SLD catalog (the core skips unknown ones silently). */
function inCatalog(messages: unknown[]): boolean {
  return (messages as Layout[]).every((message) =>
    (message.updateComponents?.components ?? []).every(
      (part) => typeof part.component === "string" && sldCatalog.components.has(part.component),
    ),
  );
}

/** The surfaces the messages describe, or null when the renderer refuses any of them. */
function build(messages: unknown[]) {
  if (!inCatalog(messages)) return null;
  const processor = new MessageProcessor([sldCatalog]);
  const errors = processor.processMessagesWithErrors(messages);
  return errors.length ? null : [...processor.model.surfacesMap.values()];
}

/** One surface the assistant drew. The renderer checks every message against the SLD catalog. */
export default function SurfaceView({ messages, locked, onAction, onBroken }: Props) {
  const [surfaces] = useState(() => {
    try {
      return build(messages);
    } catch {
      return null;
    }
  });
  useEffect(() => {
    const listening = (surfaces ?? []).map((surface) =>
      surface.onAction.subscribe((action) => onAction(action as SurfaceAction)),
    );
    return () => listening.forEach((subscription) => subscription.unsubscribe());
  }, [surfaces, onAction]);
  useEffect(() => {
    if (!surfaces) onBroken();
  }, [surfaces, onBroken]);
  if (!surfaces) return null;
  return (
    <SurfaceLocked.Provider value={locked}>
      <div className={styles.surface}>
        {surfaces.map((surface) => (
          <A2uiSurface key={surface.id} surface={surface} />
        ))}
      </div>
    </SurfaceLocked.Provider>
  );
}
