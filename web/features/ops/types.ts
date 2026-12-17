import type { Policy, PolicyTemplate } from "@/lib/sld";

export type ParamSchema = Record<string, { type?: string; title?: string; default?: unknown }>;

export type PolicyTemplateWithParams = PolicyTemplate & {
  param_schema?: ParamSchema;
  /** What enforce does to a match; null: the template only detects. */
  fix: string | null;
  /** The account-scan checks this template answers. */
  scan_checks: string[];
};

/** A policy with its newest run, as the list brings it. */
export type ListedPolicy = Policy & { last_run: PolicyRun | null };

export type { Policy };

export interface PolicyRunResource {
  id?: string;
  name?: string;
  type?: string;
  az?: string;
  tags?: Record<string, string>;
}

export interface PolicyRun {
  id: number;
  policy_id: number;
  status: string;
  mode: string;
  matched_count: number | null;
  acted_count: number | null;
  username: string | null;
  created_at: string | null;
  summary?: { error?: string; resources?: PolicyRunResource[] } | null;
}

