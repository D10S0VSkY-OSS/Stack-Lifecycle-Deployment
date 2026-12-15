const FORMULA_PREFIXES = ["=", "+", "-", "@", "\t", "\r"];

/** One CSV cell: nested values as JSON, formula-looking text defused with a
 * leading quote (OWASP CSV injection), quoted when it holds a separator. */
export function csvCell(value: unknown): string {
  let s =
    value === null || value === undefined
      ? ""
      : typeof value === "object"
        ? JSON.stringify(value)
        : String(value);
  if (s && FORMULA_PREFIXES.includes(s[0])) s = `'${s}`;
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

export function toCsv(data: object[]): string {
  const rows = data as Record<string, unknown>[];
  if (!rows.length) return "";
  const headers = Object.keys(rows[0]);
  return [
    headers.map(csvCell).join(","),
    ...rows.map((r) => headers.map((h) => csvCell(r[h])).join(",")),
  ].join("\n");
}

/** Client-side export of a list of plain objects to a downloaded CSV file. */
export function exportCsv(filename: string, data: object[]): void {
  if (!data.length) return;
  downloadText(filename, toCsv(data), "text/csv;charset=utf-8");
}

/** Saves text as a local file download. */
export function downloadText(filename: string, text: string, type: string): void {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}
