import type { ParamSchema } from "../types";

/** The template's declared defaults, as the starting params of a new policy. */
export function defaultParams(schema: ParamSchema | undefined): Record<string, unknown> {
  return Object.fromEntries(
    Object.entries(schema ?? {})
      .filter(([, spec]) => spec.default !== undefined)
      .map(([key, spec]) => [key, spec.default]),
  );
}

const RUN_VARIANT: Record<string, "default" | "secondary"> = {
  SUCCESS: "default",
  PENDING: "secondary",
  RUNNING: "secondary",
};

/** Badge variant of a policy run status (PENDING/RUNNING/SUCCESS/FAILED). */
export function runVariant(status: string): "default" | "secondary" | "destructive" {
  return RUN_VARIANT[status.toUpperCase()] ?? "destructive";
}
