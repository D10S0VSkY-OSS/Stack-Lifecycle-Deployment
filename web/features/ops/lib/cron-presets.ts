/**
 * The schedule builder's shapes and the cron each one writes. `presetOf` reads a cron
 * back when it has one of these shapes, so an existing schedule opens in its preset and
 * gets a readable description; anything else is "advanced".
 */

export type Preset =
  | { kind: "weekdays"; hour: number; minute: number }
  | { kind: "daily"; hour: number; minute: number }
  | { kind: "weekly"; weekday: number; hour: number; minute: number }
  | { kind: "hours"; every: number; minute: number };

export type PresetKind = Preset["kind"] | "advanced";

/** The dispatcher refuses anything more frequent than every 3 hours. */
export const EVERY_HOURS = [3, 4, 6, 8, 12] as const;

const CRON_OF: { [K in Preset["kind"]]: (p: Extract<Preset, { kind: K }>) => string } = {
  weekdays: (p) => `${p.minute} ${p.hour} * * 1-5`,
  daily: (p) => `${p.minute} ${p.hour} * * *`,
  weekly: (p) => `${p.minute} ${p.hour} * * ${p.weekday}`,
  hours: (p) => `${p.minute} */${p.every} * * *`,
};

export function cronOf(preset: Preset): string {
  return (CRON_OF[preset.kind] as (p: Preset) => string)(preset);
}

const NUMBER = "(\\d{1,2})";
const SHAPES: [RegExp, (m: number[]) => Preset][] = [
  [new RegExp(`^${NUMBER} ${NUMBER} \\* \\* 1-5$`), ([minute, hour]) => ({ kind: "weekdays", hour, minute })],
  [new RegExp(`^${NUMBER} ${NUMBER} \\* \\* \\*$`), ([minute, hour]) => ({ kind: "daily", hour, minute })],
  [
    new RegExp(`^${NUMBER} ${NUMBER} \\* \\* ([0-6])$`),
    ([minute, hour, weekday]) => ({ kind: "weekly", weekday, hour, minute }),
  ],
  [new RegExp(`^${NUMBER} \\*/${NUMBER} \\* \\* \\*$`), ([minute, every]) => ({ kind: "hours", every, minute })],
];

function inRange(p: Preset): boolean {
  const hourOk = !("hour" in p) || p.hour <= 23;
  const everyOk = p.kind !== "hours" || (EVERY_HOURS as readonly number[]).includes(p.every);
  return p.minute <= 59 && hourOk && everyOk;
}

export function presetOf(cron: string): Preset | null {
  const text = cron.trim().replace(/\s+/g, " ");
  for (const [shape, build] of SHAPES) {
    const match = shape.exec(text);
    const preset = match ? build(match.slice(1).map(Number)) : null;
    if (preset && inRange(preset)) return preset;
  }
  return null;
}

/** "06:05" from an hour and a minute; the inverse of an `<input type="time">` value. */
export const clock = (hour: number, minute: number) =>
  `${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")}`;

export function parseClock(value: string): { hour: number; minute: number } {
  const [hour, minute] = value.split(":").map(Number);
  return { hour: hour || 0, minute: minute || 0 };
}
