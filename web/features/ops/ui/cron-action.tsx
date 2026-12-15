"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Button, Input } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { isValidCron } from "../lib/cron";

/** Inline cron input + button; validates the expression before calling `submit`. */
export function CronAction({
  label,
  buttonLabel,
  initial = "",
  placeholder = "0 3 * * *",
  submit,
  onDone,
}: {
  label: string;
  buttonLabel: string;
  initial?: string;
  placeholder?: string;
  submit: (cron: string) => Promise<unknown>;
  onDone?: () => void;
}) {
  const t = useTranslations("ops.cron");
  const [cron, setCron] = useState(initial);
  const valid = isValidCron(cron);
  const save = useMutation({ mutationFn: () => submit(cron.trim()), onSuccess: onDone });
  return (
    <span className="flex flex-col items-end gap-1">
      <span className="flex items-center gap-2">
        <Input
          aria-invalid={Boolean(cron) && !valid}
          aria-label={label}
          className="h-8 w-32 font-mono text-xs"
          onChange={(e) => setCron(e.target.value)}
          placeholder={placeholder}
          value={cron}
        />
        <Button disabled={!valid || save.isPending} onClick={() => save.mutate()} size="sm" variant="outline">
          {buttonLabel}
        </Button>
      </span>
      {cron && !valid ? <span className="text-xs text-destructive">{t("invalid")}</span> : null}
      {save.isError ? <span className="text-xs text-destructive">{save.error.message}</span> : null}
    </span>
  );
}
