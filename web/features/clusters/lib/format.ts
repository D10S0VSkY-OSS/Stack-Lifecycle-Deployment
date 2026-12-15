import type { FieldValue } from "./api";

const UNITS: [number, string][] = [[86400, "d"], [3600, "h"], [60, "m"], [1, "s"]];

/** "3d", "5h", "12m": how long ago an object was created, as kubectl shows it. */
export function age(iso: string | null, now = Date.now()): string {
  if (!iso) return "—";
  const seconds = Math.max(0, Math.floor((now - Date.parse(iso)) / 1000));
  const [size, unit] = UNITS.find(([s]) => seconds >= s) ?? [1, "s"];
  return `${Math.floor(seconds / size)}${unit}`;
}

/** A summary field as one line; booleans go through `yesNo`. */
export function fieldText(value: FieldValue | undefined, yesNo: (v: boolean) => string): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return yesNo(value);
  if (Array.isArray(value)) return value.length ? value.join(", ") : "—";
  if (typeof value === "object") {
    const pairs = Object.entries(value).map(([k, v]) => `${k}=${String(v)}`);
    return pairs.length ? pairs.join(", ") : "—";
  }
  return String(value);
}

const CPU: Record<string, number> = { n: 1e-6, u: 1e-3, m: 1, "": 1000 };
const MEMORY: Record<string, number> = { Ki: 2 ** 10, Mi: 2 ** 20, Gi: 2 ** 30, Ti: 2 ** 40, k: 1e3, M: 1e6, G: 1e9, "": 1 };

function sum(text: string | null, scale: Record<string, number>): number | null {
  if (!text) return null;
  let total = 0;
  for (const part of text.split("+")) {
    const match = /^\s*([0-9.]+)([A-Za-z]*)\s*$/.exec(part);
    const factor = match ? scale[match[2]] : undefined;
    if (!match || factor === undefined) return null;
    total += Number(match[1]) * factor;
  }
  return total;
}

/** Millicores; pods report one quantity per container, joined with "+". */
export function cpu(text: string | null): string {
  const m = sum(text, CPU);
  return m === null ? (text ?? "—") : `${Math.round(m)}m`;
}

export function memory(text: string | null): string {
  const bytes = sum(text, MEMORY);
  return bytes === null ? (text ?? "—") : `${Math.round(bytes / 2 ** 20)} MiB`;
}
