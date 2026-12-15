"use client";

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Button, Label, Textarea } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { sld } from "@/lib/sld";
import type { Verdict } from "../types";

const SAMPLE = JSON.stringify(
  {
    phase: "admission",
    deployment: { name: "web", stack: "s3", project: "core" },
    variables: { region: "eu-west-1" },
  },
  null,
  2,
);

/** Tries the policy being edited against a sample input; nothing is saved. */
export function OpaTestPanel({ base, rego }: { base: string; rego: string }) {
  const t = useTranslations("ops.opa");
  const [input, setInput] = useState(SAMPLE);
  const run = useMutation({
    mutationFn: () =>
      sld<Verdict>(`${base}/opa-policy-evaluations`, {
        method: "POST",
        body: JSON.stringify({ rego, input: JSON.parse(input) as object }),
      }),
  });
  return (
    <section className="flex flex-col gap-2">
      <Label htmlFor="opa-sample">{t("sample")}</Label>
      <Textarea
        className="font-mono text-xs"
        id="opa-sample"
        onChange={(e) => setInput(e.target.value)}
        rows={8}
        value={input}
      />
      <div>
        <Button
          disabled={run.isPending || !rego.trim()}
          onClick={() => run.mutate()}
          type="button"
          variant="outline"
        >
          {t("try")}
        </Button>
      </div>
      {run.error ? (
        <p className="text-sm text-destructive">{run.error.message}</p>
      ) : null}
      {run.data ? (
        <div aria-live="polite" className="text-sm">
          <p className={run.data.allowed ? "text-primary" : "text-destructive"}>
            {run.data.allowed ? t("allowed") : t("denied")}
          </p>
          <ul className="list-disc pl-5">
            {run.data.denies.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
          {run.data.require_plan_json ? (
            <p className="text-muted-foreground">{t("needsPlan")}</p>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
