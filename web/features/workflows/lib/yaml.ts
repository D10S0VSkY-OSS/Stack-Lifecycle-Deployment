/** Minimal block-YAML emitter for JSON-shaped values (maps, lists, scalars),
 * used to export workflow definitions like the legacy dashboard did. */

const PLAIN = /^[A-Za-z_][A-Za-z0-9_.\/-]*$/;
const RESERVED = /^(true|false|null|yes|no|on|off|y|n|~)$/i;

/** Strings stay plain only when YAML cannot read them as anything else. */
function scalar(value: unknown): string {
  if (value === null || value === undefined) return "null";
  if (typeof value === "string") {
    return PLAIN.test(value) && !RESERVED.test(value) ? value : JSON.stringify(value);
  }
  return String(value);
}

const isMap = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);

const isEmpty = (v: unknown) =>
  (Array.isArray(v) && v.length === 0) || (isMap(v) && Object.keys(v).length === 0);

function inline(v: unknown): string {
  if (Array.isArray(v)) return "[]";
  if (isMap(v)) return "{}";
  return scalar(v);
}

function block(value: unknown, indent: string): string[] {
  if (Array.isArray(value)) {
    return value.flatMap((item) => {
      if (!isEmpty(item) && (isMap(item) || Array.isArray(item))) {
        const [first, ...rest] = block(item, `${indent}  `);
        return [`${indent}- ${first.trimStart()}`, ...rest];
      }
      return [`${indent}- ${inline(item)}`];
    });
  }
  return Object.entries(value as Record<string, unknown>).flatMap(([key, item]) => {
    const k = scalar(key);
    if (!isEmpty(item) && (isMap(item) || Array.isArray(item))) {
      return [`${indent}${k}:`, ...block(item, `${indent}  `)];
    }
    return [`${indent}${k}: ${inline(item)}`];
  });
}

export function toYaml(value: Record<string, unknown>): string {
  return `${block(value, "").join("\n")}\n`;
}
