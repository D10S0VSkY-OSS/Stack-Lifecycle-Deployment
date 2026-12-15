"use client";

import { useState } from "react";
import { Button, Textarea } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import type { Steps } from "../../types";

/** Low-code: the definition as JSON, applied back to the builder on demand. */
export function JsonPanel({ steps, onApply }: { steps: Steps; onApply: (s: Steps) => void }) {
  const t = useTranslations("workflows");
  const [text, setText] = useState(() => JSON.stringify({ environments: steps }, null, 2));
  const [error, setError] = useState<string | null>(null);
  const apply = () => {
    try {
      const parsed = JSON.parse(text) as { environments?: unknown };
      const envs = parsed.environments;
      if (!envs || typeof envs !== "object" || Array.isArray(envs)) throw new Error(t("noEnvironments"));
      setError(null);
      onApply(envs as Steps);
    } catch (err) {
      setError(err instanceof SyntaxError ? t("invalidJson") : String((err as Error).message));
    }
  };
  return (
    <div className="flex flex-col gap-2">
      <label className="text-xs text-muted-foreground" htmlFor="wf-json">{t("jsonHint")}</label>
      <Textarea className="min-h-96" code id="wf-json" onChange={(e) => setText(e.target.value)} value={text} />
      {error ? <p className="text-sm text-destructive" role="alert">{error}</p> : null}
      <Button className="self-start" onClick={apply} size="sm" variant="outline">{t("applyJson")}</Button>
    </div>
  );
}
