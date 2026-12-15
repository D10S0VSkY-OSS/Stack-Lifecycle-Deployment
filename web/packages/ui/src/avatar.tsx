import { AvatarPhoto } from "./avatar-photo";
import styles from "./controls.module.css";

/** Two letters from a name: "aws-vpc-prod" → "AV", "Ana Ruiz" → "AR". */
export function initials(name: string): string {
  const words = name
    .trim()
    .split(/[\s_\-./]+/)
    .filter(Boolean);
  const letters = words.length > 1 ? words[0]![0]! + words[1]![0]! : (words[0] ?? "?").slice(0, 2);
  return letters.toUpperCase();
}

const TONES = ["slate", "cyan", "ink", "green", "orange", "violet", "rose"] as const;
export type AvatarTone = (typeof TONES)[number];

/** A stable tone per name, so the same person keeps the same colour. */
export function toneFor(name: string): AvatarTone {
  let hash = 0;
  for (const char of name) hash = (hash * 31 + char.charCodeAt(0)) >>> 0;
  return TONES[hash % TONES.length]!;
}

type AvatarProps = {
  name: string;
  tone?: AvatarTone;
  /** Square with solid colour (entities) or round and soft (people). */
  shape?: "round" | "square";
  size?: number;
  /** Decorative when the name is already written next to it. */
  decorative?: boolean;
  /** The person's photo; the initials stay underneath and show when it fails. */
  src?: string;
};

export function Avatar({ name, tone, shape = "round", size = 28, decorative, src }: AvatarProps) {
  return (
    <span
      aria-hidden={decorative || undefined}
      aria-label={decorative ? undefined : name}
      className={styles.avatar}
      data-shape={shape}
      data-tone={tone ?? toneFor(name)}
      role={decorative ? undefined : "img"}
      style={{ width: size, height: size, fontSize: Math.max(10, Math.round(size * 0.38)) }}
      title={decorative ? undefined : name}
    >
      {initials(name)}
      {src ? <AvatarPhoto key={src} src={src} /> : null}
    </span>
  );
}

export function AvatarStack({
  names,
  max = 4,
  label,
  srcOf,
}: {
  names: string[];
  max?: number;
  label?: string;
  /** Each person's photo, when there may be one. */
  srcOf?: (name: string) => string | undefined;
}) {
  const shown = names.slice(0, max);
  return (
    <span aria-label={label} className={styles.stack} role="group">
      {shown.map((name) => (
        <Avatar key={name} name={name} size={26} src={srcOf?.(name)} />
      ))}
      {names.length > max ? <span className={styles.more}>+{names.length - max}</span> : null}
    </span>
  );
}
