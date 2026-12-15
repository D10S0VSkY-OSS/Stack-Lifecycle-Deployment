/**
 * Next firings of a five-field cron read in an IANA zone, as the dispatcher
 * (croniter in the schedule's zone) computes them. Used only to preview: the API
 * stays the authority. Unsupported syntax answers null, never a wrong preview.
 */

const RANGES = [
  [0, 59],
  [0, 23],
  [1, 31],
  [1, 12],
  [0, 7],
] as const;
const DAY_NAMES = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"];
const MONTH_NAMES = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
const QUARTER = 15 * 60_000; // every zone offset is a multiple of 15 minutes
const HORIZON_DAYS = 366;

type Fields = { sets: Set<number>[]; anyDom: boolean; anyDow: boolean };

function value(token: string, field: number): number {
  const names = field === 4 ? DAY_NAMES : field === 3 ? MONTH_NAMES : [];
  const named = names.indexOf(token.toLowerCase());
  if (named >= 0) return field === 3 ? named + 1 : named;
  if (!/^\d+$/.test(token)) return Number.NaN;
  return Number(token);
}

function part(text: string, field: number, into: Set<number>): boolean {
  const [range, stepText] = text.split("/");
  const [lo, hi] = RANGES[field];
  const step = stepText === undefined ? 1 : Number(stepText);
  const [a, b] = range === "*" ? [lo, hi] : range.split("-").map((t) => value(t, field));
  const end = range.includes("-") || range === "*" || stepText !== undefined ? (b ?? hi) : a;
  if (![a, end, step].every(Number.isInteger) || step < 1 || a < lo || end > hi || a > end) {
    return false;
  }
  for (let v = a; v <= end; v += step) into.add(field === 4 ? v % 7 : v);
  return true;
}

export function parseCron(cron: string): Fields | null {
  const fields = cron.trim().split(/\s+/);
  if (fields.length !== 5) return null;
  const sets = fields.map(() => new Set<number>());
  const ok = fields.every((f, i) => f.split(",").every((p) => part(p, i, sets[i])));
  return ok ? { sets, anyDom: fields[2] === "*", anyDow: fields[4] === "*" } : null;
}

type Local = { month: number; day: number; hour: number; minute: number; dow: number };

function localParts(format: Intl.DateTimeFormat, at: number): Local {
  const parts = Object.fromEntries(format.formatToParts(at).map((p) => [p.type, p.value]));
  return {
    month: Number(parts.month),
    day: Number(parts.day),
    hour: Number(parts.hour) % 24,
    minute: Number(parts.minute),
    dow: DAY_NAMES.indexOf(String(parts.weekday).toLowerCase().slice(0, 3)),
  };
}

function dayMatches(f: Fields, l: Local): boolean {
  const dom = f.sets[2].has(l.day);
  const dow = f.sets[4].has(l.dow);
  if (f.anyDom || f.anyDow) return dom && dow; // cron: both restricted means either
  return dom || dow;
}

function blockMatches(f: Fields, l: Local): boolean {
  return f.sets[3].has(l.month) && f.sets[1].has(l.hour) && dayMatches(f, l);
}

/** The next `count` instants (ms) after `from`, or null when the cron can't be read. */
export function nextRuns(cron: string, timeZone: string, count = 3, from = Date.now()): number[] | null {
  const fields = parseCron(cron);
  if (!fields) return null;
  let format: Intl.DateTimeFormat;
  try {
    format = new Intl.DateTimeFormat("en-US", {
      timeZone, hourCycle: "h23", month: "numeric", day: "numeric",
      hour: "numeric", minute: "numeric", weekday: "short",
    }); // prettier-ignore
  } catch {
    return null;
  }
  const minutes = [...fields.sets[0]].sort((a, b) => a - b);
  const found: number[] = [];
  const last = from + HORIZON_DAYS * 86_400_000;
  for (let block = Math.floor(from / QUARTER) * QUARTER; block < last && found.length < count; block += QUARTER) {
    const local = localParts(format, block);
    if (!blockMatches(fields, local)) continue;
    const hits = minutes.filter((m) => m >= local.minute && m < local.minute + 15);
    found.push(...hits.map((m) => block + (m - local.minute) * 60_000).filter((t) => t > from));
  }
  return found.slice(0, count);
}
