import type { ScanModel } from "../types";

/** Static IaC scan (stack source) rather than a live cloud-account scan. */
export const isIacScan = (scanner: string) => scanner === "checkov" || scanner === "trivy";

/** What a scan looked at: a stack's code, a Kubernetes cluster or a cloud account. */
export function scanKind(scan: { scanner: string; provider: string }) {
  if (isIacScan(scan.scanner)) return "iac";
  return scan.provider === "kubernetes" ? "kubernetes" : "cloud";
}

export const SEVERITIES = ["critical", "high", "medium", "low", "informational"] as const;

/** The scan's stored summary (JSON written by the scanners), tolerant of old rows. */
export function scanModel(summary: string | null): ScanModel {
  let raw: Record<string, unknown> = {};
  try {
    const parsed: unknown = JSON.parse(summary || "{}");
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) raw = parsed as Record<string, unknown>;
  } catch {
    // Legacy rows hold free text: no structured findings.
  }
  return {
    severity: (raw.severity as Record<string, number>) ?? {},
    findings: Array.isArray(raw.findings) ? (raw.findings as ScanModel["findings"]) : [],
    shown: typeof raw.shown === "number" ? raw.shown : null,
    totalFail: typeof raw.total_fail === "number" ? raw.total_fail : null,
    error: typeof raw.error === "string" && raw.error ? raw.error : null,
  };
}

/** Only http(s) remediation links are rendered (the summary is scanner output). */
export const safeUrl = (url?: string) => (url && /^https?:\/\//i.test(url) ? url : undefined);
