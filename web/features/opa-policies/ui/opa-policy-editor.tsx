"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button, Input, Label, Select, Switch, Textarea } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { sld } from "@/lib/sld";
import type { OpaExample, OpaPolicy } from "../types";
import { OpaTestPanel } from "./opa-test-panel";

type Props = {
  base: string;
  policy: OpaPolicy | null;
  examples: OpaExample[];
  onDone: () => void;
};

/** Create or change one Rego policy; OPA compiles it before it is saved. */
export function OpaPolicyEditor({ base, policy, examples, onDone }: Props) {
  const t = useTranslations("ops.opa");
  const qc = useQueryClient();
  const [name, setName] = useState(policy?.name ?? "");
  const [rego, setRego] = useState(policy?.rego ?? "");
  const [enabled, setEnabled] = useState(policy?.enabled ?? true);
  const save = useMutation({
    mutationFn: () =>
      sld<OpaPolicy>(
        policy ? `${base}/opa-policies/${policy.id}` : `${base}/opa-policies`,
        {
          method: policy ? "PUT" : "POST",
          body: JSON.stringify({ name, rego, enabled }),
        },
      ),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["opa-policies", base] });
      onDone();
    },
  });
  return (
    <section className="flex flex-col gap-3 rounded-lg border border-border p-4">
      <div className="flex flex-wrap items-end gap-3">
        <div className="flex flex-col gap-1">
          <Label htmlFor="opa-name">{t("name")}</Label>
          <Input
            id="opa-name"
            onChange={(e) => setName(e.target.value)}
            value={name}
          />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="opa-example">{t("example")}</Label>
          <Select
            id="opa-example"
            onChange={(e) =>
              setRego(
                examples.find((x) => x.key === e.target.value)?.rego ?? rego,
              )
            }
            value=""
          >
            <option value="">{t("pickExample")}</option>
            {examples.map((x) => (
              <option key={x.key} value={x.key}>
                {x.description}
              </option>
            ))}
          </Select>
        </div>
        <div className="flex items-center gap-2">
          <Switch
            checked={enabled}
            id="opa-enabled"
            onCheckedChange={setEnabled}
          />
          <Label htmlFor="opa-enabled">{t("enabled")}</Label>
        </div>
      </div>
      <Label htmlFor="opa-rego">{t("rego")}</Label>
      <Textarea
        className="font-mono text-xs"
        id="opa-rego"
        onChange={(e) => setRego(e.target.value)}
        rows={16}
        spellCheck={false}
        value={rego}
      />
      {save.error ? (
        <p className="text-sm text-destructive" role="alert">
          {save.error.message}
        </p>
      ) : null}
      <div className="flex gap-2">
        <Button
          disabled={save.isPending || !name || !rego.trim()}
          onClick={() => save.mutate()}
          type="button"
        >
          {t("save")}
        </Button>
        <Button onClick={onDone} type="button" variant="ghost">
          {t("cancel")}
        </Button>
      </div>
      <OpaTestPanel base={base} rego={rego} />
    </section>
  );
}
