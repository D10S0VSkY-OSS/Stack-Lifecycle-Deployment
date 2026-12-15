import type { Policy, PolicyTemplate } from "@/lib/sld";

export type ParamSchema = Record<string, { type?: string; title?: string; default?: unknown }>;

export type PolicyTemplateWithParams = PolicyTemplate & { param_schema?: ParamSchema };

export type { Policy };

export interface PolicyRunResource {
  id?: string;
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

