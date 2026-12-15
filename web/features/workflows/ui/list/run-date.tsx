"use client";

import { useIntlTag } from "@/lib/i18n-client";

/** A run's start as a readable date; nothing when the API did not send one. */
export function RunDate({ at }: { at: string | null | undefined }) {
  const format = new Intl.DateTimeFormat(useIntlTag(), { dateStyle: "medium", timeStyle: "short" });
  const time = Date.parse(at ?? "");
  if (!time) return null;
  return <time dateTime={at ?? undefined}>{format.format(time)}</time>;
}
