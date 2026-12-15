"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Badge, Card } from "@sld/ui";
import { scansApi } from "@/features/records/lib/scans-v2";
import { scanKind, scanModel } from "@/features/records/lib/scan-model";
import type { ScanResult } from "@/features/records/types";
import { useTranslations } from "@/lib/i18n-client";
import { useGovernance } from "../lib/use-governance";

/** Each cloud account's newest finished scan (the list comes newest first). */
export function latestPerAccount(scans: ScanResult[]): ScanResult[] {
  const seen = new Set<string>();
  return scans.filter((scan) => {
    const key = `${scan.provider}:${scan.account_id}`;
    if (scanKind(scan) !== "cloud" || scan.status !== "SUCCESS" || seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

const highOrCritical = (scan: ScanResult) => {
  const severity = scanModel(scan.summary).severity;
  return (severity.critical ?? 0) + (severity.high ?? 0);
};

/** What the account scans found, beside the rules that can watch and fix it. */
export function AccountFindings() {
  const t = useTranslations("ops.policies");
  const { ws } = useGovernance();
  const { data } = useQuery({
    queryKey: ["scans", ws],
    queryFn: () => scansApi(ws).list(),
    enabled: Boolean(ws),
  });
  const latest = latestPerAccount(data ?? []);
  return (
    <Card className="flex flex-col gap-3 p-5">
      <h2 className="text-sm font-semibold text-muted-foreground">{t("findingsTitle")}</h2>
      <p className="text-sm text-muted-foreground">{t("findingsHelp")}</p>
      {latest.length ? (
        <ul className="m-0 flex list-none flex-col gap-2 p-0">
          {latest.map((scan) => (
            <li className="flex flex-wrap items-center gap-3 text-sm" key={scan.id}>
              <span className="font-medium">{scan.target ?? `${scan.provider} #${scan.account_id}`}</span>
              <Badge>{t("findingsFailed", { count: scan.fail_count ?? 0 })}</Badge>
              <Badge>{t("findingsHigh", { count: highOrCritical(scan) })}</Badge>
              <Link className="underline" href={`/scans/${scan.id}`}>{t("findingsOpen")}</Link>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm">{t("findingsNone")}</p>
      )}
    </Card>
  );
}
