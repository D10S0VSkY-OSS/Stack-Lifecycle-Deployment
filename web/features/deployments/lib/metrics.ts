const DAY_MS = 86_400_000;

const dayIndex = (iso: string, now: number) => Math.floor((now - Date.parse(iso)) / DAY_MS);

/** How many dates fall on each of the last `days` days, oldest first. */
export function dailyCounts(dates: string[], days: number, now = Date.now()): number[] {
  const counts = Array<number>(days).fill(0);
  for (const date of dates) {
    const ago = dayIndex(date, now);
    if (ago >= 0 && ago < days) counts[days - 1 - ago]! += 1;
  }
  return counts;
}

/** Running total per day: how the collection grew over the last `days` days. */
export function cumulative(dates: string[], days: number, now = Date.now()): number[] {
  const before = dates.filter((d) => dayIndex(d, now) >= days).length;
  let total = before;
  return dailyCounts(dates, days, now).map((count) => (total += count));
}

/** The last seven days against the seven before: counts and the relative change in %. */
export function weekOverWeek(dates: string[], now = Date.now()) {
  const days = dailyCounts(dates, 14, now);
  const previous = days.slice(0, 7).reduce((a, b) => a + b, 0);
  const current = days.slice(7).reduce((a, b) => a + b, 0);
  const change = previous === 0 ? null : ((current - previous) / previous) * 100;
  return { current, previous, change };
}

/** Whole days since a date (0 for today or the future). */
export const daysSince = (iso: string, now = Date.now()) => Math.max(0, dayIndex(iso, now));

/** Share in whole percent; 0 when there is nothing to divide. */
export const percent = (part: number, whole: number) =>
  whole ? Math.round((part / whole) * 100) : 0;
