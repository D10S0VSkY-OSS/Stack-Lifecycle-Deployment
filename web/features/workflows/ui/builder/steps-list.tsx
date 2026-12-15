"use client";

import { Badge, Button, DataTable } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import { kindOf, needsOf } from "../../lib/definition";
import { stepDetail, stepLabel } from "../../lib/step-view";
import type { Steps } from "../../types";

type Row = { key: string };

/** Accessible alternative to the canvas: every step, what it waits for and
 * how; select one to edit (and connect) it in the inspector. */
export function StepsList({ steps, selected, onSelect }: { steps: Steps; selected: string | null; onSelect: (key: string) => void }) {
  const t = useTranslations("workflows");
  const rows: Row[] = Object.keys(steps).map((key) => ({ key }));
  return (
    <div className="flex flex-col gap-2">
      <p className="text-xs text-muted-foreground">{t("listHint")}</p>
      <DataTable<Row>
        columns={[
          {
            key: "key",
            header: t("node"),
            render: (r) => (
              <Button aria-pressed={r.key === selected} onClick={() => onSelect(r.key)} size="sm" variant="ghost">
                {stepLabel(r.key, steps[r.key])}
              </Button>
            ),
          },
          { key: "kind", header: t("addStep"), render: (r) => <Badge variant="secondary">{t(`kinds.${kindOf(steps[r.key] ?? {})}`)}</Badge> },
          { key: "detail", header: "", render: (r) => <span className="font-mono text-xs">{stepDetail(steps[r.key] ?? {})}</span> },
          { key: "needs", header: t("dependsOn"), render: (r) => needsOf(steps, r.key).join(", ") || "—" },
          { key: "when", header: t("when.label"), render: (r) => t(`when.${steps[r.key]?.when ?? "success"}`) },
        ]}
        data={rows}
        emptyLabel={t("empty")}
        getRowKey={(r) => r.key}
      />
    </div>
  );
}
