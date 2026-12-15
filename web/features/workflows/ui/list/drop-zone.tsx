"use client";

import { FileUp } from "lucide-react";
import { useState, type DragEvent } from "react";
import { useTranslations } from "@/lib/i18n-client";
import styles from "./list.module.css";

const ACCEPT = ".json,.yaml,.yml,application/json,application/x-yaml";

/** A label around a (visually hidden, still focusable) file input that also takes drops. */
export function DropZone({
  onFile,
  disabled,
}: {
  onFile: (file: File) => void;
  disabled: boolean;
}) {
  const t = useTranslations("workflowList");
  const [over, setOver] = useState(false);
  const drag = (on: boolean) => (event: DragEvent) => {
    event.preventDefault();
    setOver(on);
  };
  const onDrop = (event: DragEvent) => {
    drag(false)(event);
    const file = event.dataTransfer.files[0];
    if (file && !disabled) onFile(file);
  };
  return (
    <label
      className={styles.dropzone}
      data-over={over}
      onDragLeave={drag(false)}
      onDragOver={drag(true)}
      onDrop={onDrop}
    >
      <FileUp aria-hidden size={28} />
      <strong className="text-foreground">{t("dropTitle")}</strong>
      <span>{t("dropAction")}</span>
      <input
        accept={ACCEPT}
        aria-describedby="wf-drop-hint"
        className={styles.visuallyHidden}
        disabled={disabled}
        onChange={(e) => {
          const file = e.target.files?.[0];
          e.target.value = "";
          if (file) onFile(file);
        }}
        type="file"
      />
      <span className="text-xs" id="wf-drop-hint">
        {t("dropHint")}
      </span>
    </label>
  );
}
