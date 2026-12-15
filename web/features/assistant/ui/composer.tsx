"use client";

import { Button } from "@sld/ui";
import { Send, Square } from "lucide-react";
import { useTranslations } from "@/lib/i18n-client";
import type { KeyboardEvent } from "react";
import styles from "./chat.module.css";

type Props = {
  id: string;
  draft: string;
  running: boolean;
  onDraft: (value: string) => void;
  onSubmit: () => void;
  onStop: () => void;
};

/** Message box: Enter sends, Shift+Enter adds a line; while running the button stops the run. */
export function Composer(props: Props) {
  const { id, draft, running, onDraft, onSubmit, onStop } = props;
  const t = useTranslations("assistant");
  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key !== "Enter" || event.shiftKey) return;
    event.preventDefault();
    onSubmit();
  };
  return (
    <form className={styles.composer} onSubmit={(event) => (event.preventDefault(), onSubmit())}>
      <label htmlFor={id} className="sld-visually-hidden">
        {t("inputLabel")}
      </label>
      <textarea
        id={id}
        value={draft}
        placeholder={t("placeholder")}
        onChange={(event) => onDraft(event.target.value)}
        onKeyDown={onKeyDown}
      />
      {running ? (
        <Button variant="secondary" onClick={onStop} aria-label={t("stop")}>
          <Square size={16} aria-hidden="true" />
        </Button>
      ) : (
        <Button type="submit" aria-label={t("send")} disabled={!draft.trim()}>
          <Send size={16} aria-hidden="true" />
        </Button>
      )}
    </form>
  );
}
