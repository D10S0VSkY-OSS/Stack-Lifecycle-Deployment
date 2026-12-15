/** Dates as people read them: relative and in the browser's zone; exact ones for tooltips. */

const SPANISH = "es-ES";
const MINUTE = 60_000;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

function makeFormats(tag: string) {
  return {
    relative: new Intl.RelativeTimeFormat(tag, { numeric: "auto" }),
    time: new Intl.DateTimeFormat(tag, { hour: "2-digit", minute: "2-digit" }),
    weekday: new Intl.DateTimeFormat(tag, { weekday: "short", day: "numeric", month: "short" }),
    exact: new Intl.DateTimeFormat(tag, { dateStyle: "full", timeStyle: "short" }),
    exactUtc: new Intl.DateTimeFormat(tag, { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" }),
  };
}

const cache = new Map<string, ReturnType<typeof makeFormats>>();

/** The formatters of one regional tag (es-ES, en-GB…), built once each. */
function formats(tag: string) {
  const found = cache.get(tag) ?? makeFormats(tag);
  cache.set(tag, found);
  return found;
}

/** "dentro de 3 horas", "hace 2 días" (in the tag's language). */
export function fromNow(at: number, now = Date.now(), tag = SPANISH): string {
  const { relative } = formats(tag);
  const diff = at - now;
  const size = Math.abs(diff);
  if (size < HOUR) return relative.format(Math.round(diff / MINUTE), "minute");
  if (size < DAY) return relative.format(Math.round(diff / HOUR), "hour");
  return relative.format(Math.round(diff / DAY), "day");
}

const midnight = (at: number) => new Date(at).setHours(0, 0, 0, 0);

/** "hoy 06:00", "mañana 06:00", "lun, 14 dic 06:00" in the browser's zone. */
export function calendar(at: number, now = Date.now(), tag = SPANISH): string {
  const { relative, weekday, time } = formats(tag);
  const days = Math.round((midnight(at) - midnight(now)) / DAY);
  const day = Math.abs(days) <= 1 ? relative.format(days, "day") : weekday.format(at);
  return `${day} ${time.format(at)}`;
}

/**
 * Within a day, both ("dentro de 3 horas · hoy 20:00"); further ahead the day says it
 * ("mañana 06:00", "mié, 9 dic 20:00"); a past instant, relative ("hace 2 horas").
 */
export function whenLabel(iso: string, now = Date.now(), tag = SPANISH): string {
  const at = Date.parse(iso);
  if (at <= now) return fromNow(at, now, tag);
  const day = calendar(at, now, tag);
  return at - now < DAY ? `${fromNow(at, now, tag)} · ${day}` : day;
}

/** Tooltip: the exact local time and the same instant in UTC. */
export function exactLabel(iso: string, tag = SPANISH): string {
  const { exact, exactUtc } = formats(tag);
  const at = Date.parse(iso);
  return `${exact.format(at)} · ${exactUtc.format(at)} UTC`;
}

/** The API sends naive UTC ISO strings; read them as UTC. */
export const utcIso = (value: string) => (/[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`);
