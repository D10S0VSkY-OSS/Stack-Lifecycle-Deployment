"use client";

import { useMutation } from "@tanstack/react-query";
import { Button } from "@sld/ui";
import { scansApi } from "@/features/records/lib/scans-v2";
import { useWorkspaces } from "@/features/workspaces/lib/use-workspaces";
import { useTranslations } from "@/lib/i18n-client";

/** Starts a security scan (Prowler) of an AWS binding; progress lives in Scans. */
export function ScanButton({ legacyId, label }: { legacyId: number; label: string }) {
  const t = useTranslations("ops.providers");
  const ws = useWorkspaces().current?.slug ?? "";
  const scan = useMutation({ mutationFn: () => scansApi(ws).scanAccount("aws", legacyId) });
  return (
    <span className="flex items-center gap-2">
      <Button aria-label={label} disabled={scan.isPending} onClick={() => scan.mutate()} size="sm" variant="outline">
        {t("scan")}
      </Button>
      {scan.isSuccess ? <span className="text-xs text-muted-foreground" role="status">{t("scanStarted")}</span> : null}
      {scan.isError ? <span className="text-xs text-destructive" role="alert">{scan.error.message}</span> : null}
    </span>
  );
}
