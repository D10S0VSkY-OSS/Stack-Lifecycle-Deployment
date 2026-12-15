export const LOGO_MAX_BYTES = 2 * 1024 * 1024;
/** What the API (the real check) or this early UX check can say about a logo. */
export type LogoProblem = "type" | "size" | "decode";

/** File signatures: the declared MIME type alone is the browser's guess from the name. */
const SIGNATURES: Record<string, (bytes: Uint8Array) => boolean> = {
  "image/png": (b) => [0x89, 0x50, 0x4e, 0x47].every((v, i) => b[i] === v),
  "image/jpeg": (b) => b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff,
  "image/webp": (b) =>
    String.fromCharCode(...b.slice(0, 4)) === "RIFF" &&
    String.fromCharCode(...b.slice(8, 12)) === "WEBP",
};

/**
 * PNG, JPEG or WebP (by type and by content) and at most 2 MB; `null` when it passes.
 * UX only: it spares a pointless upload. The API sniffs, decodes and redraws it again.
 */
export async function logoProblem(file: Blob): Promise<LogoProblem | null> {
  const matches = SIGNATURES[file.type];
  if (!matches) return "type";
  if (file.size > LOGO_MAX_BYTES) return "size";
  const head = new Uint8Array(await file.slice(0, 12).arrayBuffer());
  return matches(head) ? null : "type";
}
