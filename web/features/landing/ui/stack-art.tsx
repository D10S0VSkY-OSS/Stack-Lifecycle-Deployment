/** Decorative greyscale art: thin isometric layers, the stack drawn as lines. */
export function StackArt({ className }: { className?: string }) {
  const layers = [0, 1, 2, 3, 4, 5, 6];
  return (
    <svg aria-hidden className={className} fill="none" viewBox="0 0 400 400">
      {layers.map((i) => (
        <path d={`M200 ${80 + i * 34} L360 ${160 + i * 34} L200 ${240 + i * 34} L40 ${160 + i * 34} Z`}
          key={i} stroke="currentColor" strokeOpacity={0.15 + i * 0.12} strokeWidth={1} />
      ))}
    </svg>
  );
}
