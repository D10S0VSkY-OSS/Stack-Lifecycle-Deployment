"use client";

import { Badge } from "@sld/ui";
import { Dialog } from "@sld/ui/dialog";
import { useTranslations } from "@/lib/i18n-client";
import { FixLink } from "./fix-link";
import { safeUrl } from "../lib/scan-model";
import type { Finding } from "../types";

const FIELDS = ["region", "resource", "detail", "risk", "remediation"] as const;

/** Side drawer with one finding's full detail. */
export function FindingDialog({ finding, account, onClose }: {
  finding: Finding | null;
  account?: string;
  onClose: () => void;
}) {
  const t = useTranslations("records.scans");
  const common = useTranslations("common");
  const url = safeUrl(finding?.remediation_url);
  return (
    <Dialog closeLabel={common("close")} onClose={onClose} open={finding !== null} size="side" title={t("findingTitle")}>
      {finding ? (
        <div className="flex flex-col gap-3 text-sm">
          <p><Badge variant="secondary">{finding.severity}</Badge> {finding.service}</p>
          <h3 className="font-semibold">{finding.check}</h3>
          <dl className="grid grid-cols-[7rem_1fr] gap-2">
            {FIELDS.map((f) => [
              <dt className="text-muted-foreground" key={`${f}-t`}>{t(f)}</dt>,
              <dd className="m-0 whitespace-pre-wrap break-all" key={`${f}-d`}>{finding[f] || "—"}</dd>,
            ])}
          </dl>
          {account ? <div><FixLink account={account} checkId={finding.check_id} /></div> : null}
          {url ? <a href={url} rel="noopener noreferrer" target="_blank">{t("remediationGuide")}</a> : null}
        </div>
      ) : null}
    </Dialog>
  );
}
