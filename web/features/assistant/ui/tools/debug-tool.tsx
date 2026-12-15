import { useTranslations } from "@/lib/i18n-client";
import styles from "../chat.module.css";
import type { ToolProps } from "./tool-props";

function pretty(raw: string): string {
  try {
    return JSON.stringify(JSON.parse(raw), null, 2);
  } catch {
    return raw;
  }
}

/** Any tool without its own renderer: name, state, and args/result on demand. */
export function DebugTool({ name, args, result }: ToolProps) {
  const t = useTranslations("assistant");
  const state = result ? (result.error ? t("toolFailed") : t("toolDone")) : t("toolRunning");
  return (
    <li className={styles.tool}>
      <details>
        <summary>
          <strong>{t("toolUsed", { name })}</strong>
          <span>{state}</span>
        </summary>
        <pre aria-label={t("toolArgs")}>{pretty(args)}</pre>
        {result && <pre aria-label={t("toolResult")}>{result.error ?? pretty(result.text)}</pre>}
      </details>
    </li>
  );
}
