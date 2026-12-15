"use client";

import { useEffect, useRef } from "react";

/** A muted clip that plays only while on screen, and never with reduced motion. */
export function LoopVideo({ src, poster, label, className }: {
  src: string;
  poster: string;
  label: string;
  className?: string;
}) {
  const ref = useRef<HTMLVideoElement>(null);
  useEffect(() => {
    const video = ref.current;
    if (!video || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const observer = new IntersectionObserver(([entry]) => {
      if (entry?.isIntersecting) void video.play().catch(() => undefined);
      else video.pause();
    });
    observer.observe(video);
    return () => observer.disconnect();
  }, []);
  return (
    <video aria-label={label} className={className} loop muted playsInline poster={poster}
      preload="none" ref={ref} src={src} />
  );
}
