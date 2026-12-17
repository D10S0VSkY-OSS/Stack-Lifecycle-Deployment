export interface ScanResult {
  id: number;
  provider: string;
  account_id: number | null;
  scanner: string;
  target: string | null;
  squad: string;
  environment: string;
  status: string;
  fail_count: number | null;
  pass_count: number | null;
  summary: string | null;
  username: string | null;
}

export interface Finding {
  severity: string;
  service?: string;
  check?: string;
  check_id?: string;
  region?: string;
  resource?: string;
  detail?: string;
  risk?: string;
  remediation?: string;
  remediation_url?: string;
}

export interface ScanModel {
  severity: Record<string, number>;
  findings: Finding[];
  shown: number | null;
  totalFail: number | null;
  error: string | null;
}
