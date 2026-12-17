"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Badge, Card } from "@sld/ui";
import { BrandSpinner } from "@/features/shell/ui/brand-spinner";
import { useTranslations } from "@/lib/i18n-client";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { scansApi } from "../lib/scans-v2";
import { SEVERITIES, scanKind, scanModel } from "../lib/scan-model";
import type { ScanModel, ScanResult } from "../types";
import { DeleteScanButton } from "./delete-scan-button";
import { ScanFindings } from "./scan-findings";

function Counter({ label, value }: { label: string; value: number }) {
  return (
    <Card className="flex flex-col items-center gap-1 p-3">
      <span className="text-lg font-semibold">{value}</span>
      <span className="text-xs text-muted-foreground">{label}</span>
    </Card>
  );
}

function Notices({ scan, model }: { scan: ScanResult; model: ScanModel }) {
  const t = useTranslations("records.scans");
  const truncated = model.shown !== null && model.totalFail && model.shown < model.totalFail;
  return (
    <>
      {model.error ? <p className="text-sm text-destructive" role="alert">{t("incomplete", { error: model.error })}</p> : null}
      {truncated ? <p className="text-xs text-muted-foreground">{t("truncated", { shown: model.shown ?? 0, total: model.totalFail ?? 0 })}</p> : null}
      {!model.findings.length && Boolean(scan.fail_count) && !model.error ? (
        <p className="text-sm text-muted-foreground">{t("noDetail", { count: scan.fail_count })}</p>
      ) : null}
    </>
  );
}

/** One security scan: severity counters, pass/fail and its failing findings. */
/** Findings are only read here; Governance rules watch the account and may fix them. */
function FixInGovernance() {
  const copy = useTranslations("screens.scans");
  return (
    <p className="rounded-md border border-border p-3 text-sm">
      <strong>{copy("fixTitle")}</strong> {copy("fixHelp")} <Link href="/policies">{copy("fixLink")}</Link>
    </p>
  );
}

export function ScanDetail({ id }: { id: string }) {
  const t = useTranslations("records.scans");
  const router = useRouter();
  const ws = useWorkspaces().current?.slug ?? "";
  const { data: scan, isLoading } = useQuery({
    queryKey: ["scan", ws, id],
    queryFn: () => scansApi(ws).get(id),
    enabled: Boolean(ws),
  });
  if (isLoading) return <div className="flex h-64 items-center justify-center"><BrandSpinner size={40} /></div>;
  if (!scan) return <p className="text-muted-foreground">{t("notFound")}</p>;
  const model = scanModel(scan.summary);
  const kind = scanKind(scan);
  return (
    <div className="flex flex-col gap-4">
      <Link className="text-sm text-primary no-underline hover:underline" href="/scans">← {t("back")}</Link>
      <div className="flex flex-wrap items-center gap-2">
        <h1 className="text-xl font-bold text-foreground">{t("title", { id: scan.id })}</h1>
        <Badge variant="secondary">{t(kind)}</Badge>
        <span className="text-sm text-muted-foreground">
          {scan.target ? `${scan.target} · ` : ""}{scan.squad} / {scan.environment} · {t("status")} {scan.status}
        </span>
        <span className="ml-auto"><DeleteScanButton id={scan.id} onDeleted={() => router.push("/scans")} /></span>
      </div>
      <div className="grid grid-cols-3 gap-3 sm:grid-cols-7">
        {SEVERITIES.map((s) => <Counter key={s} label={s} value={model.severity[s] ?? 0} />)}
        <Counter label={t("pass")} value={scan.pass_count ?? 0} />
        <Counter label={t("fail")} value={scan.fail_count ?? 0} />
      </div>
      <Notices model={model} scan={scan} />
      {kind === "cloud" && (scan.fail_count ?? 0) > 0 ? <FixInGovernance /> : null}
      <ScanFindings account={scan.account_id ? `${scan.provider}:${String(scan.account_id)}` : undefined} findings={model.findings} />
    </div>
  );
}
