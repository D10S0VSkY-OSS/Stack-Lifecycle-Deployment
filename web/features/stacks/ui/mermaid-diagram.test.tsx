// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MermaidDiagram, svgDataUrl } from "./mermaid-diagram";

const mermaid = vi.hoisted(() => ({ initialize: vi.fn(), render: vi.fn() }));
vi.mock("mermaid", () => ({ default: mermaid }));

afterEach(cleanup);

describe("MermaidDiagram", () => {
  it("draws the diagram in strict mode with text labels, labelled", async () => {
    mermaid.render.mockResolvedValue({ svg: "<svg><text>A</text></svg>" });
    render(<MermaidDiagram label="Topology diagram" source="flowchart LR\nA-->B" />);
    const image = await screen.findByRole("img", { name: "Topology diagram" });
    expect(image.getAttribute("src")).toBe(svgDataUrl("<svg><text>A</text></svg>"));
    expect(mermaid.initialize).toHaveBeenCalledWith(
      expect.objectContaining({ securityLevel: "strict", htmlLabels: false, flowchart: { htmlLabels: false } }),
    );
  });

  it("never puts a hostile SVG into the page, only an inert image of it", async () => {
    const evil = '<svg onload="alert(1)"><image href="https://evil.example/x"/><script>alert(2)</script></svg>';
    mermaid.render.mockResolvedValue({ svg: evil });
    const { container } = render(<MermaidDiagram label="Topology diagram" source="flowchart LR" />);
    const image = await screen.findByRole("img", { name: "Topology diagram" });
    expect(image.tagName).toBe("IMG");
    expect(image.getAttribute("src")?.startsWith("data:image/svg+xml;")).toBe(true);
    expect(container.querySelector("svg, image, script, [onload]")).toBeNull();
  });

  it("falls back to the source as code when mermaid cannot draw it", async () => {
    mermaid.render.mockRejectedValue(new Error("parse error"));
    render(<MermaidDiagram label="Topology diagram" source="not a diagram" />);
    await waitFor(() => expect(screen.getByText("not a diagram").closest("pre")?.getAttribute("aria-busy")).toBe("false"));
    expect(screen.queryByRole("img")).toBeNull();
  });
});
