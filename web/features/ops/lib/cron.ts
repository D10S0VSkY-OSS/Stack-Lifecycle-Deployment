import { z } from "zod";

// One cron field: *, numbers, names, ranges, lists and steps (e.g. */5, 1-5, mon-fri).
const FIELD = /^(\*|[0-9a-z]+(-[0-9a-z]+)?)(\/\d+)?(,(\*|[0-9a-z]+(-[0-9a-z]+)?)(\/\d+)?)*$/i;

/** Five-field cron expression; the API (croniter) does the full check. */
export const cronSchema = z
  .string()
  .trim()
  .refine((value) => {
    const fields = value.split(/\s+/);
    return fields.length === 5 && fields.every((f) => FIELD.test(f));
  }, "cron");

export function isValidCron(value: string): boolean {
  return cronSchema.safeParse(value).success;
}
