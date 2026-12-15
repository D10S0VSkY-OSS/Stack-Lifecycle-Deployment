"use client";

import { Button } from "@sld/ui";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import {
  needsConfirmation,
  parseOverviewChange,
  type OverviewChange,
  type Undo,
} from "@/features/analytics/lib/overview-changes";
import { useOverviewEditor } from "@/features/analytics/ui/use-overview-editor";
import { useTranslations } from "@/lib/i18n-client";
import { parseJson, UiActionSchema } from "../../lib/ui-tools";
import { DebugTool } from "./debug-tool";
import type { ToolProps } from "./tool-props";
import styles from "./tools.module.css";

type Step = "idle" | "confirm" | "saving" | "applied" | "undone" | "cancelled" | "failed";

const TEXT: Record<OverviewChange["kind"], string> = {
  add: "overviewAdd",
  remove: "overviewRemove",
  move: "overviewMove",
  color: "overviewColor",
};

/** An Overview change the assistant asked for. Additions, moves and recolours apply at
 * once (live results only) with a one-click undo; a removal waits for Apply. */
export function OverviewActionCard(props: ToolProps) {
  const t = useTranslations("assistant.tools.ui");
  const save = useOverviewEditor();
  const router = useRouter();
  const text = props.result?.error ? undefined : props.result?.text;
  const action = parseJson(UiActionSchema, text);
  const change = action ? parseOverviewChange(action) : null;
  const [step, setStep] = useState<Step>("idle");
  const [undo, setUndo] = useState<Undo | null>(null);
  const [reason, setReason] = useState("");
  const run = (work: () => Promise<unknown>, done: Step) => {
    setStep("saving");
    work().then(
      () => setStep(done),
      (error: unknown) => {
        setReason(error instanceof Error ? error.message : String(error));
        setStep("failed");
      },
    );
  };
  const apply = (picked: OverviewChange) =>
    run(async () => {
      const back = await save(picked);
      setUndo(() => back);
      router.push("/");
    }, "applied");
  const { claimLive } = props;
  const latest = useRef({ change, apply });
  latest.current = { change, apply };
  useEffect(() => {
    // Once, and only for a live result: history replays just show the card.
    const { change: arrived, apply: start } = latest.current;
    if (!arrived || !claimLive?.()) return;
    if (needsConfirmation(arrived)) setStep("confirm");
    else start(arrived);
  }, [text, claimLive]);
  if (!props.result) return null;
  if (!action || !change) return <DebugTool {...props} />;
  const values = { title: String(action.title ?? ""), position: Number(action.position) };
  return (
    <li className={styles.card}>
      <p className={styles.title}>
        {t(step === "confirm" ? "overviewConfirmRemove" : TEXT[change.kind], values)}
      </p>
      {step === "confirm" && (
        <div className={styles.options}>
          <Button size="sm" onClick={() => apply(change)}>
            {t("overviewApply")}
          </Button>
          <Button size="sm" variant="ghost" onClick={() => setStep("cancelled")}>
            {t("overviewCancel")}
          </Button>
        </div>
      )}
      {step === "applied" && undo && (
        <div className={styles.options}>
          <Button size="sm" variant="outline" onClick={() => run(undo, "undone")}>
            {t("overviewUndo")}
          </Button>
        </div>
      )}
      {step === "undone" && <p className={styles.meta}>{t("overviewUndone")}</p>}
      {step === "cancelled" && <p className={styles.meta}>{t("overviewCancelled")}</p>}
      {step === "failed" && <p role="alert">{t("overviewFailed", { reason })}</p>}
    </li>
  );
}
