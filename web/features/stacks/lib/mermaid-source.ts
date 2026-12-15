/** Minimal hast shape of a `pre` node as react-markdown hands it to a component. */
type HastNode = {
  type?: string;
  tagName?: string;
  value?: string;
  properties?: { className?: unknown };
  children?: HastNode[];
};

/** The diagram source of a ```mermaid fenced block, else null (any other `pre`). */
export function mermaidSource(pre: HastNode | undefined): string | null {
  const code = pre?.children?.find((child) => child.tagName === "code");
  const classes = code?.properties?.className;
  if (!Array.isArray(classes) || !classes.includes("language-mermaid")) return null;
  return (code?.children ?? []).map((child) => child.value ?? "").join("").trim() || null;
}
