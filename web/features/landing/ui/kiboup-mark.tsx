/* The kiboUp mark: the node graph of kiboup.com (web/public/icon-128.svg), drawn
   without its tile so it takes the text colour. */
const NODES =
  "M54.13 67.58L16.73 30.08L12.87 33.92L50.27 71.42zM53.74 71.75L101.04 39.45L97.96 34.95L50.66 67.25zM50.27 71.42L79.57 100.92L83.43 97.08L54.13 67.58zM49.89 68.06L24.69 108.36L29.31 111.24L54.51 70.94zM36.4 69.5a15.8 15.8 0 1 0 31.6 0a15.8 15.8 0 1 0 -31.6 0zM4.6 32a10.2 10.2 0 1 0 20.4 0a10.2 10.2 0 1 0 -20.4 0zM91.7 37.2a7.8 7.8 0 1 0 15.6 0a7.8 7.8 0 1 0 -15.6 0zM74.7 99a6.8 6.8 0 1 0 13.6 0a6.8 6.8 0 1 0 -13.6 0zM14.6 109.8a12.4 12.4 0 1 0 24.8 0a12.4 12.4 0 1 0 -24.8 0z";

/** Decorative: the name is always written next to it. */
export function KiboupMark({ className }: { className?: string }) {
  return (
    <svg aria-hidden className={className} fill="currentColor" viewBox="0 0 104 104">
      <path d={NODES} transform="translate(-4.4 -20.5)" />
    </svg>
  );
}
