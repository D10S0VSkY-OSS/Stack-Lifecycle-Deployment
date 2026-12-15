/** A tiny trend line with a soft area under it; decorative, so hidden from readers. */
export function Sparkline({
  values,
  width = 96,
  height = 36,
  color = "currentColor",
}: {
  values: number[];
  width?: number;
  height?: number;
  color?: string;
}) {
  if (values.length < 2 || values.every((v) => v === 0)) return null;
  const max = Math.max(...values);
  const min = Math.min(...values);
  const span = max - min || 1;
  const step = width / (values.length - 1);
  const points = values.map(
    (v, i) =>
      `${(i * step).toFixed(1)},${(height - 2 - ((v - min) / span) * (height - 4)).toFixed(1)}`,
  );
  const line = points.join(" ");
  return (
    <svg aria-hidden height={height} viewBox={`0 0 ${width} ${height}`} width={width}>
      <polygon fill={color} opacity={0.12} points={`0,${height} ${line} ${width},${height}`} />
      <polyline
        fill="none"
        points={line}
        stroke={color}
        strokeLinejoin="round"
        strokeWidth={1.75}
      />
    </svg>
  );
}
