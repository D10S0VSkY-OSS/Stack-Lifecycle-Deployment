"use client";

import { useState } from "react";
import { Badge, Button, DataTable, Label, Select } from "@sld/ui";
import { useTranslations } from "@/lib/i18n-client";
import type { Finding } from "../types";
import { FixLink } from "./fix-link";
import { FindingDialog } from "./finding-dialog";

const SEVERITY_VARIANT: Record<string, "destructive" | "secondary"> = { critical: "destructive", high: "destructive" };

/** Failing findings with a region filter and a detail drawer. */
export function ScanFindings({ findings, account }: { findings: Finding[]; account?: string }) {
  const t = useTranslations("records.scans");
  const [region, setRegion] = useState("");
  const [open, setOpen] = useState<Finding | null>(null);
  const regions = [...new Set(findings.map((f) => f.region).filter(Boolean))] as string[];
  const rows = region ? findings.filter((f) => f.region === region) : findings;
  return (
    <div className="flex flex-col gap-3">
      {regions.length > 1 ? (
        <div className="flex max-w-xs flex-col gap-1.5">
          <Label htmlFor="scan-region">{t("region")}</Label>
          <Select id="scan-region" onChange={(e) => setRegion(e.target.value)} value={region}>
            <option value="">{t("allRegions")}</option>
            {regions.map((r) => <option key={r} value={r}>{r}</option>)}
          </Select>
        </div>
      ) : null}
      <DataTable<Finding>
        columns={[
          { key: "severity", header: t("severity"), width: "110px", render: (f) => <Badge variant={SEVERITY_VARIANT[f.severity] ?? "secondary"}>{f.severity}</Badge> },
          { key: "service", header: t("service"), width: "130px" },
          { key: "check", header: t("check") },
          { key: "region", header: t("region"), width: "130px" },
          { key: "open", header: "", align: "right", render: (f) => (
            <span className="flex items-center justify-end gap-2">
              {account ? <FixLink account={account} checkId={f.check_id} /> : null}
              <Button onClick={() => setOpen(f)} size="sm" variant="ghost">{t("details")}</Button>
            </span>
          ) },
        ]}
        data={rows}
        emptyLabel={t("noFindings")}
        getRowKey={(_, i) => i}
      />
      <FindingDialog account={account} finding={open} onClose={() => setOpen(null)} />
    </div>
  );
}
