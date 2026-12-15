import type { ChartSpec, ChartTable } from "../contracts";
import type { ChartInput } from "./chart-input";

/** A spec and its rows, ready for the chart builders. */
export function tableInput(spec: ChartSpec, table: ChartTable, title: string, other: string) {
  const input: ChartInput = {
    ...table,
    type: spec.type,
    title,
    group_column: table.group_column ?? undefined,
    currency: table.currency ?? undefined,
    options: { ...spec.options, otherLabel: other },
  };
  return input;
}
