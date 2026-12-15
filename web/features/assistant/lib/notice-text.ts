import { z } from "zod";
import type { Notice } from "../contracts";

const driverSchema = z.object({
  label: z.string().optional(),
  name: z.string(),
  delta: z.union([z.string(), z.number()]).transform(String),
});
export type Driver = z.infer<typeof driverSchema>;

const PAGE =
  /^\/(deploys|stacks|schedules|policies|scans|finops|activity)(\/\d{1,12})?(\?[^\s]*)?$/;
/** API evidence paths and the web page each one opens (no stack or policy detail pages). */
const ALIASES: [RegExp, string][] = [
  [/^\/deployments\//, "/deploys/"],
  [/^\/stacks\/[^/?]+$/, "/stacks"],
  [/^\/policies\/\d+$/, "/policies"],
];

/** Evidence links stay inside the web: a known section, maybe one numeric id. */
export function evidenceHref(href: string): string | null {
  const raw = href.startsWith("/") ? href : `/${href}`;
  const path = ALIASES.reduce((p, [from, to]) => p.replace(from, to), raw);
  return PAGE.test(path) ? path : null;
}

/** What caused a notice, when the routine added it (top changes, failing resources). */
export function noticeDrivers(notice: Notice): Driver[] {
  const parsed = z.array(driverSchema).safeParse(notice.facts.drivers);
  return parsed.success ? parsed.data : [];
}
