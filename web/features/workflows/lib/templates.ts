import type { Steps } from "../types";

export type TemplateId = "promote" | "blueGreen" | "rollback" | "localstack";

/** First catalogue stack matching the patterns in order, else the first stack. */
const pick = (stacks: string[], ...patterns: RegExp[]) =>
  patterns.map((p) => stacks.find((s) => p.test(s))).find(Boolean) ?? stacks[0] ?? "";

const at = (x: number, y: number) => ({ position: { x, y } });

function promote(stacks: string[]): Steps {
  const stack_name = pick(stacks, /.*/);
  return {
    deploy_dev: { stack_name, environment: "dev", ...at(0, 0) },
    deploy_pre: { stack_name, environment: "pre", needs: ["deploy_dev"], ...at(300, 0) },
    approve_pro: { kind: "approval", stage: "pro", needs: ["deploy_pre"], approvers: [], ...at(600, 0) },
    deploy_pro: { stack_name, environment: "pro", needs: ["approve_pro"], ...at(900, 0) },
  };
}

function blueGreen(stacks: string[]): Steps {
  const stack_name = pick(stacks, /.*/);
  return {
    deploy_green: { stack_name, environment: "pro", variables: { color: "green" }, ...at(0, 100) },
    healthy: {
      kind: "condition",
      stage: "pro",
      needs: ["deploy_green"],
      condition: { node: "deploy_green", output: "healthy", op: "truthy" },
      ...at(300, 100),
    },
    switch_traffic: { kind: "approval", stage: "pro", needs: ["healthy"], when: "true", ...at(600, 0) },
    retire_blue: {
      kind: "notify",
      stage: "pro",
      needs: ["switch_traffic"],
      message: "Green is live; blue can be retired",
      ...at(900, 0),
    },
    rollback_green: {
      kind: "rollback",
      stage: "pro",
      target: "deploy_green",
      needs: ["healthy"],
      when: "false",
      ...at(600, 200),
    },
  };
}

function deployWithRollback(stacks: string[]): Steps {
  const stack_name = pick(stacks, /.*/);
  return {
    deploy: { stack_name, environment: "dev", ...at(0, 100) },
    notify_ok: { kind: "notify", stage: "dev", needs: ["deploy"], message: "Deploy succeeded", ...at(300, 0) },
    rollback: { kind: "rollback", stage: "dev", target: "deploy", needs: ["deploy"], when: "failure", ...at(300, 200) },
    notify_fail: {
      kind: "notify",
      stage: "dev",
      needs: ["rollback"],
      message: "Deploy failed and was rolled back",
      ...at(600, 200),
    },
  };
}

/** The example LocalStack stacks: queue and table in parallel, then the function. */
function localstack(stacks: string[]): Steps {
  return {
    bucket: { stack_name: pick(stacks, /s3-bucket/i, /s3|bucket/i), environment: "dev", ...at(0, 100) },
    queue: { stack_name: pick(stacks, /sqs-queue/i, /sqs|queue/i), environment: "dev", needs: ["bucket"], ...at(300, 0) },
    table: { stack_name: pick(stacks, /dynamodb-table/i, /dynamo|table/i), environment: "dev", needs: ["bucket"], ...at(300, 200) },
    ready: { kind: "join", stage: "dev", needs: ["queue", "table"], ...at(600, 100) },
    function: { stack_name: pick(stacks, /lambda-function/i, /lambda|function/i), environment: "dev", needs: ["ready"], ...at(900, 100) },
    rollback_function: {
      kind: "rollback",
      stage: "dev",
      target: "function",
      needs: ["function"],
      when: "failure",
      ...at(1200, 200),
    },
  };
}

export const TEMPLATES: Record<TemplateId, (stacks: string[]) => Steps> = {
  promote,
  blueGreen,
  rollback: deployWithRollback,
  localstack,
};

/** The LocalStack template only makes sense when its example stacks are registered. */
export function availableTemplates(stacks: string[]): TemplateId[] {
  const hasLocalstack = stacks.some((s) => /localstack|s3|sqs|dynamo|lambda/i.test(s));
  const ids = Object.keys(TEMPLATES) as TemplateId[];
  return ids.filter((id) => id !== "localstack" || hasLocalstack);
}
