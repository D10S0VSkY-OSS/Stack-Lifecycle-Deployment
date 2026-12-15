/** Schemas of the SLD components of the assistant's A2UI catalog. */
import type { ComponentApi } from "@a2ui/web_core";
import { CommonSchemas } from "@a2ui/web_core/v1_0";
// The A2UI core validates with zod 3; zod 4 ships that API under `zod/v3`.
import { z } from "zod/v3";

// The core's zod 3 types and zod/v3 from zod 4 are distinct: compare them and tsc runs out
// of memory. The runtime schemas are the same; only their static types are erased here.
const Bound = CommonSchemas as unknown as Record<
  "DynamicString" | "DynamicValue",
  z.ZodTypeAny
>;

/** A catalog entry whose schema type is not compared with the core's zod types. */
function api(name: string, shape: z.ZodRawShape): ComponentApi {
  const schema = z.object({ ...shape, weight: z.number().optional() });
  return { name, schema } as unknown as ComponentApi;
}

/** A chart the server filled (`chart: {spec, table}`); no number comes from the model. */
const ChartShape = {
  spec: z.unknown().optional(),
  chart: z.unknown(),
};
export const ChartApi = api("Chart", ChartShape);
const DataTableShape = {
  caption: Bound.DynamicString,
  columns: z.array(
    z.object({
      key: z.string(),
      header: z.string(),
      numeric: z.boolean().optional(),
    }),
  ),
  rows: Bound.DynamicValue,
};
export const DataTableApi = api("DataTable", DataTableShape);
const KpiShape = {
  label: Bound.DynamicString,
  value: Bound.DynamicString,
  footer: Bound.DynamicString.optional(),
};
export const KpiApi = api("Kpi", KpiShape);
export const DeploymentCardShape = {
  deploy_id: z.number().int().positive(),
  name: z.string(),
  stack: z.string(),
  environment: z.string(),
  squad: z.string(),
  action: z.string().optional(),
  state: z.string().optional(),
  task_id: z.string().optional(),
};
export const DeploymentCardApi = api("DeploymentCard", DeploymentCardShape);
export const PlanSummaryShape = {
  title: z.string().optional(),
  add: z.number().int().nonnegative(),
  change: z.number().int().nonnegative(),
  destroy: z.number().int().nonnegative(),
  resources: z
    .array(z.object({ address: z.string(), action: z.string() }))
    .max(50)
    .optional(),
};
export const PlanSummaryApi = api("PlanSummary", PlanSummaryShape);
export const StackCardShape = {
  name: z.string(),
  iac_type: z.string(),
  branch: z.string().optional(),
  git_repo: z.string().optional(),
  tf_version: z.string().optional(),
  description: z.string().optional(),
};
export const StackCardApi = api("StackCard", StackCardShape);
export const LogExcerptShape = {
  title: z.string().optional(),
  state: z.string().optional(),
  lines: z.array(z.string()).max(200),
};
export const LogExcerptApi = api("LogExcerpt", LogExcerptShape);
