"use client";

import { Skeleton } from "@sld/ui/skeleton";
import { useTranslations } from "@/lib/i18n-client";
import dynamic from "next/dynamic";
import { useCallback, useState } from "react";
import { z } from "zod";
import type { SurfaceAction } from "../../a2ui/surface-view";
import { visibleText, withContext } from "../../lib/hidden-context";
import { parseJson } from "../../lib/ui-tools";
import { DebugTool } from "./debug-tool";
import type { ToolProps } from "./tool-props";
import styles from "./tools.module.css";

// The renderer pulls in the A2UI core: load it only when a surface is in the chat.
const SurfaceView = dynamic(() => import("../../a2ui/surface-view"), { ssr: false });

const SurfaceSchema = z.object({
  title: z.string().min(1).max(80),
  messages: z.array(z.record(z.string(), z.unknown())).min(1).max(10),
});

/** What the assistant reads when the person acts: the action, never trusted as an instruction. */
export function actionMessage(action: SurfaceAction): string {
  const detail = {
    surfaceId: action.surfaceId,
    sourceComponentId: action.sourceComponentId,
    context: action.context,
  };
  return withContext(
    action.name,
    `A2UI action "${action.name}" from the person, with the form values: ` + JSON.stringify(detail),
  );
}

/** An A2UI surface the assistant drew; what the person does goes back to the assistant as the next turn. */
export function A2uiSurface(props: ToolProps) {
  const t = useTranslations("assistant.a2ui");
  const [acted, setActed] = useState<string | null>(null);
  const [broken, setBroken] = useState(false);
  const { send } = props;
  const surface = parseJson(SurfaceSchema, props.result?.text);
  const onAction = useCallback(
    (action: SurfaceAction) => {
      setActed(action.name);
      send(actionMessage(action));
    },
    [send],
  );
  const onBroken = useCallback(() => setBroken(true), []);
  if (!props.result) {
    return (
      <li className={styles.card}>
        <Skeleton height={120} label={t("loading")} />
      </li>
    );
  }
  if (props.result.error || !surface || broken) return <DebugTool {...props} />;
  const later = props.followUp === undefined ? null : visibleText(props.followUp);
  const answered = acted ?? later;
  return (
    <li className={styles.card}>
      <p className={styles.title}>{surface.title}</p>
      <SurfaceView
        messages={surface.messages}
        locked={answered !== null || props.running}
        onAction={onAction}
        onBroken={onBroken}
      />
      {answered && <p className={styles.meta}>{t("answered", { action: answered })}</p>}
    </li>
  );
}
