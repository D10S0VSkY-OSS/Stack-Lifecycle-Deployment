export type NodeKind =
  | "stack"
  | "rollback"
  | "approval"
  | "condition"
  | "join"
  | "trigger"
  | "delay"
  | "notify";
export type NodeWhen = "success" | "failure" | "always" | "true" | "false";
export type ConditionOp = "eq" | "ne" | "gt" | "lt" | "contains" | "exists" | "truthy";

export interface StepCondition {
  node: string;
  output: string;
  op?: ConditionOp;
  value?: unknown;
}

/** One node of `definition.environments`; omitted fields keep the legacy defaults. */
export interface StepDef {
  kind?: NodeKind;
  name?: string;
  stack_name?: string;
  environment?: string;
  squad?: string;
  variables?: Record<string, unknown>;
  needs?: string[];
  when?: NodeWhen;
  on_failure?: string[];
  requiresApproval?: boolean;
  approvers?: string[];
  disabled?: boolean | string;
  condition?: StepCondition;
  target?: string;
  delay_seconds?: number;
  message?: string;
  stage?: string;
  position?: { x: number; y: number };
}

export type Steps = Record<string, StepDef>;

export interface WorkflowDef {
  id: number;
  name: string;
  squad: string;
  description: string | null;
  definition: { environments?: Steps };
}

export interface RunNode {
  key: string;
  name: string | null;
  status: string;
  needs: string[];
  requires_approval: boolean;
  approved: boolean;
  disabled: boolean;
  deploy_id: number | null;
  task_id?: string | null;
  error: string | null;
  outputs?: Record<string, unknown> | null;
  kind?: NodeKind | null;
  when?: NodeWhen | null;
  stage?: string | null;
  position?: { x: number; y: number } | null;
  approvers?: string[] | null;
  stack_name?: string | null;
  environment?: string | null;
}

export interface WorkflowRun {
  id: number;
  workflow_id: number;
  status: string;
  squad: string;
  action: string | null;
  nodes: RunNode[];
}

/** Body of POST /workflows/ and PUT /workflows/{id}. */
export interface WorkflowPayload {
  name: string;
  squad: string;
  description: string;
  definition: Record<string, unknown>;
}

/** Run and node statuses as the API sends them (upper case). */
export const RUN_VARIANT: Record<string, "default" | "secondary" | "destructive"> = {
  COMPLETED: "default",
  SUCCESS: "default",
  RUNNING: "secondary",
  PENDING: "secondary",
  PENDING_APPROVAL: "secondary",
  SKIPPED: "secondary",
  FAILED: "destructive",
  BLOCKED: "destructive",
  CANCELLED: "destructive",
};

export const FINISHED = ["COMPLETED", "FAILED", "CANCELLED"];
