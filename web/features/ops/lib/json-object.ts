import { z } from "zod";

const jsonObject = z.record(z.string(), z.unknown());

export type JsonObject = z.infer<typeof jsonObject>;

/** Parses a JSON object typed into a form; blank text is an empty object. */
export function parseJsonObject(text: string): JsonObject | null {
  if (!text.trim()) return {};
  try {
    const parsed = jsonObject.safeParse(JSON.parse(text));
    return parsed.success ? parsed.data : null;
  } catch {
    return null;
  }
}
