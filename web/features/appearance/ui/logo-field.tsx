"use client";

import { Button } from "@sld/ui";
import { Trash2, Upload } from "lucide-react";
import { useId, useRef, useState } from "react";
import { useTranslations } from "@/lib/i18n-client";
import { logoProblem } from "../lib/logo";
import type { Refusal } from "./appearance-provider";
import styles from "./appearance.module.css";

type Props = {
  src?: string;
  onPick: (file: Blob) => Promise<Refusal>;
  onRemove: () => Promise<Refusal>;
};

/** Upload to the workspace: a quick local check for the obvious, the API decides. */
export function LogoField({ src, onPick, onRemove }: Props) {
  const t = useTranslations("appearance.brand");
  const input = useRef<HTMLInputElement>(null);
  const helpId = useId();
  const [problem, setProblem] = useState<Refusal>(null);
  async function pick(file: File | undefined) {
    if (!file) return;
    setProblem((await logoProblem(file)) ?? (await onPick(file)));
    if (input.current) input.current.value = "";
  }
  return (
    <div className={styles.field}>
      <span className={styles.label}>{t("logo")}</span>
      <div className={styles.logoRow}>
        <span className={styles.logoBox}>
          {src ? (
            // eslint-disable-next-line @next/next/no-img-element -- served by our API, already small
            <img alt={t("logoPreview")} src={src} />
          ) : (
            <span>{t("noLogo")}</span>
          )}
        </span>
        <input
          accept="image/png,image/jpeg,image/webp"
          aria-describedby={helpId}
          aria-label={t("upload")}
          className="sld-visually-hidden"
          onChange={(event) => void pick(event.target.files?.[0])}
          ref={input}
          type="file"
        />
        <Button onClick={() => input.current?.click()} type="button" variant="outline">
          <Upload aria-hidden size={16} />
          {t("upload")}
        </Button>
        {src ? (
          <Button onClick={async () => setProblem(await onRemove())} type="button" variant="ghost">
            <Trash2 aria-hidden size={16} />
            {t("removeLogo")}
          </Button>
        ) : null}
      </div>
      <p className={styles.help} id={helpId}>
        {t("logoHelp")}
      </p>
      {problem ? (
        <p className={styles.error} role="alert">
          {t(`errors.${problem}`)}
        </p>
      ) : null}
    </div>
  );
}
