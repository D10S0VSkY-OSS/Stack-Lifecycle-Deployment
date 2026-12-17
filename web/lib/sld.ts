import { hasDotSegment, InvalidPathIdError } from "./path-id";

/**
 * Acceso tipado a la API de SLD a través del proxy BFF (/api → API_BASE_URL,
 * que inyecta el Bearer desde la cookie httpOnly). Un 401 redirige al login.
 */

export interface Deployment {
  id: number;
  name: string;
  action: string;
  stack_name: string;
  stack_branch: string;
  environment: string;
  squad: string;
  username: string;
  task_id: string;
  created_at: string;
  updated_at: string | null;
  project_path: string;
  variables: Record<string, unknown>;
  tfvar_file?: string | null;
  protected?: boolean | null;
  requires_approval?: boolean | null;
  approved?: boolean | null;
  approved_by?: string | null;
  /** Monthly estimate from the last successful plan. */
  cost?: { monthly?: number; currency?: string; unpriced_count?: number; usage_priced?: number } | null;
  drift?: boolean | null;
  /** Last OPA decision on this deployment (admission or plan gate). */
  policy_decision?: PolicyDecision | null;
  /** on | off | partial | unknown; null = never powered off or on. */
  power_status?: "on" | "off" | "partial" | "unknown" | null;
  /** Derived by the API: aws, gcp, azure, vps, kubernetes or other. */
  cloud?: string;
  /** The stack's IaC engine (terraform when unset). */
  engine?: string;
}

export interface PolicyDecision {
  decision: "allowed" | "denied" | "unavailable" | "tampered";
  reasons: string[];
  policy_version: string;
  phase: "admission" | "plan";
  task_id?: string;
  decided_at: string;
}

export interface Stack {
  id: number;
  stack_name: string;
  git_repo: string;
  branch: string;
  description: string;
  iac_type: string;
  tf_version: string;
  project_path: string;
  squad_access: string[];
}

/** A v2 activity line (entries carry no project). */
export interface ActivityEntry {
  id: string;
  username: string;
  action: string;
  created_at: string | null;
}

export interface TaskResult {
  state: string;
  status?: string;
  module?: { command?: string; rc?: number; stdout?: unknown };
}

/** A schedule as /api/v2 answers it. */
export interface ScheduleV2 {
  id: string;
  action: string;
  target_kind: string;
  target_id: string | null;
  project_id: string | null;
  cron: string;
  timezone: string;
  enabled: boolean;
  source: string;
  owner_id: string | null;
  next_run_at: string | null;
  last_run_at: string | null;
  last_status: string | null;
  created_at: string | null;
}

export interface ScheduleRun {
  id: string;
  schedule_id: string;
  trigger: string;
  status: string;
  task_id: string | null;
  due_at: string | null;
  detail: string | null;
  created_at: string | null;
  resolved_at: string | null;
}

export interface AwsAccount {
  id: number;
  squad: string;
  environment: string;
  default_region: string | null;
  role_arn: string | null;
  use_irsa: boolean;
  created_at: string | null;
}

export interface GcpAccount {
  id: number;
  squad: string;
  environment: string;
  created_at: string | null;
}

export interface AzureAccount {
  id: number;
  squad: string;
  environment: string;
  subscription_id: string;
  tenant_id: string;
  created_at: string | null;
}

export interface CustomProviderAccount {
  id: number;
  squad: string;
  environment: string;
}

export interface SldUser {
  id: number;
  username: string;
  fullname: string | null;
  email: string | null;
  is_active: boolean;
  squad: string[];
  role: string[];
}

export interface ApiKey {
  id: number;
  name: string;
  prefix: string;
  revoked: boolean;
  api_key?: string;
}

export interface Budget {
  id: number;
  squad: string;
  amount: number;
  currency: string;
  notes: string | null;
}

export interface FinopsSummary {
  rows: {
    squad: string;
    amount: number;
    currency: string;
    deployments: number;
    spend: number;
    over_budget: boolean;
  }[];
  totals: { budget: number; deployments: number; spend: number; squads: number };
}

export interface PolicyTemplate {
  key: string;
  name: string;
  description: string;
  category: string;
  section: string;
  provider: string;
  resource: string;
  supports_enforce: boolean;
}

export interface Policy {
  id: number;
  name: string;
  template_key: string;
  params: Record<string, unknown> | null;
  mode: string;
  provider: string;
  account_id: number | null;
  region: string | null;
  squad: string;
  enabled?: boolean;
}

export interface PolicyLastRun {
  status?: string;
  finished_at?: string | null;
  matched?: number | null;
}

/** An API error carrying the `detail` the API returned, so forms can show why. */
export class SldError extends Error {
  readonly status: number;
  readonly detail: unknown;
  /** v2's error code (`PERMISSION_DENIED`…). */
  readonly code?: string;

  constructor(status: number, path: string, body: unknown) {
    const detail = (body as { detail?: unknown } | null)?.detail;
    // v2 answers {error: {code, message}} instead of v1's {detail}.
    const v2 = (body as { error?: { code?: string; message?: unknown } } | null)?.error;
    super(detailText(detail) ?? detailText(v2?.message) ?? `SLD ${String(status)} en ${path}`);
    this.name = "SldError";
    this.status = status;
    this.detail = detail;
    this.code = v2?.code;
  }
}

/** FastAPI details are a string, or a list of `{loc, msg}` validation errors or of messages. */
export function detailText(detail: unknown): string | undefined {
  if (typeof detail === "string") return detail;
  if (!Array.isArray(detail)) return undefined;
  return detail
    .map((d: string | { loc?: unknown[]; msg?: string }) =>
      typeof d === "string" ? d : [d.loc?.slice(1).join("."), d.msg].filter(Boolean).join(": "),
    )
    .join("; ");
}

export async function sld<T>(path: string, init?: RequestInit): Promise<T> {
  // Backstop: never let a crafted id walk the BFF to another endpoint.
  if (hasDotSegment(path)) throw new InvalidPathIdError(path);
  // Caller headers (an Idempotency-Key) add to the JSON content type, never replace it.
  const headers = { ...(init?.body ? { "content-type": "application/json" } : {}), ...init?.headers };
  const res = await fetch(`/api${path}`, { credentials: "include", ...init, headers });
  if (res.status === 401) {
    const returnTo = window.location.pathname + window.location.search;
    window.location.assign(`/auth/login?returnTo=${encodeURIComponent(returnTo)}`);
    throw new Error("unauthorized");
  }
  if (!res.ok) throw new SldError(res.status, path, await res.json().catch(() => null));
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

/** A keyset page of /api/v2. */
export interface Page<T> {
  items: T[];
  next_cursor: string | null;
}

/** The items of a v2 list, following next_cursor up to `max`; `path` may carry its own query. */
export async function sldAll<T>(path: string, pageSize = 200, max = Infinity): Promise<T[]> {
  const items: T[] = [];
  let cursor: string | null = null;
  do {
    const query = new URLSearchParams({ limit: String(pageSize), ...(cursor ? { cursor } : {}) });
    const page: Page<T> = await sld<Page<T>>(`${path}${path.includes("?") ? "&" : "?"}${query.toString()}`);
    items.push(...page.items);
    cursor = page.next_cursor;
  } while (cursor && items.length < max);
  return items.slice(0, max);
}
