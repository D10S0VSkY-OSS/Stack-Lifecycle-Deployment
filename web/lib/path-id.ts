/**
 * Values interpolated into API paths. A route param such as `../users` would
 * otherwise make the BFF call another endpoint with the person's session.
 */
export class InvalidPathIdError extends Error {
  constructor(value: unknown) {
    super(`Invalid path id: ${JSON.stringify(String(value))}`);
    this.name = "InvalidPathIdError";
  }
}

/** Numeric database ids: deployments, stacks, scans, workflows, runs… */
export function isNumericId(value: unknown): boolean {
  return /^\d+$/.test(String(value ?? ""));
}

/** Any other key (task uuid, stack name, node key): an allowlist, never a leading dot. */
export function isPathKey(value: unknown): boolean {
  return /^[A-Za-z0-9_-][A-Za-z0-9_.-]*$/.test(String(value ?? ""));
}

/** A numeric id, safe to put in a path; throws on anything else. */
export function pathId(value: unknown): string {
  if (!isNumericId(value)) throw new InvalidPathIdError(value);
  return String(value);
}

/** A non-numeric key, encoded as one path segment; throws on dot segments. */
export function pathKey(value: unknown): string {
  if (!isPathKey(value)) throw new InvalidPathIdError(value);
  return encodeURIComponent(String(value));
}

/** True when a path has `.`/`..` segments, literal or percent-encoded. */
export function hasDotSegment(path: string): boolean {
  const pathname = path.split("?")[0] ?? "";
  return pathname
    .split("/")
    .some((segment) => /^(\.|%2e){1,2}$/i.test(segment) || /%2f|%5c|\\/i.test(segment));
}
