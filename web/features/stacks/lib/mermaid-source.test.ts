import { describe, expect, it } from "vitest";
import { mermaidSource } from "./mermaid-source";

const pre = (className: unknown, text: string) => ({
  tagName: "pre",
  children: [{ tagName: "code", properties: { className }, children: [{ type: "text", value: text }] }],
});

describe("mermaidSource", () => {
  it("returns the source of a mermaid fenced block", () => {
    expect(mermaidSource(pre(["language-mermaid"], "flowchart LR\n  A --> B\n"))).toBe("flowchart LR\n  A --> B");
  });

  it("ignores other languages, empty blocks and missing nodes", () => {
    expect(mermaidSource(pre(["language-hcl"], "x"))).toBeNull();
    expect(mermaidSource(pre(undefined, "x"))).toBeNull();
    expect(mermaidSource(pre(["language-mermaid"], "  "))).toBeNull();
    expect(mermaidSource(undefined)).toBeNull();
  });
});
