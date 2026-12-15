import { z } from "zod";
import {
  ChartSpecSchema,
  ChartTableSchema,
} from "@/features/analytics/contracts";

// Tool payloads come from the model: validate before rendering, fall back to the debug view.

export const ProposeChartSchema = z.object({
  spec: ChartSpecSchema,
  table: ChartTableSchema,
});

export const AskChoiceSchema = z.object({
  question: z.string().min(1).max(500),
  options: z.array(z.string().min(1).max(200)).min(2).max(5),
});

/** A UI action (`navigate`, `toggle_theme`, `highlight`); each field is checked when run. */
export const UiActionSchema = z
  .object({
    action: z.string().max(40),
    path: z.string().max(500).optional(),
    title: z.string().max(200).nullish(),
    theme: z.string().max(10).nullish(),
    target: z.string().max(40).optional(),
  })
  .passthrough();

/** Parsed and validated JSON, or null for partial, malformed or unexpected payloads. */
export function parseJson<S extends z.ZodType>(
  schema: S,
  raw: string | undefined,
) {
  if (!raw) return null;
  try {
    const parsed = schema.safeParse(JSON.parse(raw));
    return parsed.success ? (parsed.data as z.output<S>) : null;
  } catch {
    return null;
  }
}
