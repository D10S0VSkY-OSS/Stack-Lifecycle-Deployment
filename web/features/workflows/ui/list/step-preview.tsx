import { useTranslations } from "@/lib/i18n-client";
import { previewColumns } from "../../lib/list-view";
import type { Steps } from "../../types";
import styles from "./list.module.css";

/** The steps as chips, column by column (dev → pre → approval → pro); decorative, the text says it. */
export function StepPreview({ steps }: { steps: Steps }) {
  const t = useTranslations("workflowList");
  const columns = previewColumns(steps);
  return (
    <span aria-hidden className={styles.preview}>
      {columns.map((column, index) => (
        <span className={styles.previewGroup} key={column[0]?.key ?? index}>
          {index ? <span className={styles.arrow}>→</span> : null}
          <span className={styles.previewColumn}>
            {column.map((step) => (
              <span className={styles.step} data-kind={step.kind} key={step.key}>
                {step.environment ?? t(`kinds.${step.kind}`)}
              </span>
            ))}
          </span>
        </span>
      ))}
    </span>
  );
}
