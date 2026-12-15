"use client";

import { useEffect, useId, useState } from "react";

/**
 * A Mermaid diagram drawn in the browser. Mermaid loads only when a diagram is shown,
 * with securityLevel "strict" and SVG text labels only. The README comes from a
 * tenant's repo, so the SVG is shown as an image: an <img> runs no script and loads
 * nothing external, whatever the SVG holds. Unreadable sources stay as code.
 */
export function MermaidDiagram({ source, label }: { source: string; label: string }) {
  const id = `mermaid-${useId().replace(/[^a-zA-Z0-9-]/g, "")}`;
  const [svg, setSvg] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let live = true;
    const dark = document.documentElement.dataset.theme === "dark";
    import("mermaid")
      .then(async ({ default: mermaid }) => {
        mermaid.initialize({
          startOnLoad: false,
          securityLevel: "strict",
          htmlLabels: false,
          flowchart: { htmlLabels: false },
          theme: dark ? "dark" : "neutral",
        });
        const drawn = await mermaid.render(id, source);
        if (live) setSvg(drawn.svg);
      })
      .catch(() => live && setFailed(true));
    return () => {
      live = false;
    };
  }, [id, source]);

  if (failed || svg === null) {
    return (
      <pre aria-busy={!failed}>
        <code>{source}</code>
      </pre>
    );
  }
  return (
    <figure className="my-3 overflow-x-auto">
      <img alt={label} className="mx-auto max-w-full" src={svgDataUrl(svg)} />
    </figure>
  );
}

/** The SVG as an image source; inside an <img> it is inert (no script, no fetches). */
export function svgDataUrl(svg: string): string {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}
