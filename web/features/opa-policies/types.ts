export type OpaPolicy = {
  id: string;
  name: string;
  description: string;
  rego: string;
  enabled: boolean;
  version: number;
  updated_by: string;
  updated_at: string;
};

export type OpaExample = { key: string; description: string; rego: string };

export type Verdict = {
  allowed: boolean;
  denies: string[];
  require_plan_json: boolean;
};
