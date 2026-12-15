"use client";

import { Button } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { useState } from "react";
import { AskChoiceSchema, parseJson } from "../../lib/ui-tools";
import { DebugTool } from "./debug-tool";
import type { ToolProps } from "./tool-props";
import styles from "./tools.module.css";

/** The assistant asks; each option answers as if the person had typed it. */
export function AskChoice(props: ToolProps) {
  const t = useTranslations("assistant.tools");
  const [picked, setPicked] = useState<string | null>(null);
  const choice = parseJson(AskChoiceSchema, props.result?.text);
  if (props.result?.error || !choice) return <DebugTool {...props} />;
  const chosen = picked ?? props.followUp ?? null;
  const answered = chosen !== null;
  const pick = (option: string) => {
    setPicked(option);
    props.send(option);
  };
  return (
    <li className={styles.card}>
      <p className={styles.title}>{choice.question}</p>
      <ul className={styles.options} aria-label={t("options")}>
        {choice.options.map((option) => (
          <li key={option}>
            <Button
              size="small"
              variant={option === chosen ? "primary" : "secondary"}
              aria-pressed={option === chosen}
              disabled={answered || props.running}
              onClick={() => pick(option)}
            >
              {option}
            </Button>
          </li>
        ))}
      </ul>
      {answered && <p className={styles.meta}>{t("answered", { option: chosen })}</p>}
    </li>
  );
}
