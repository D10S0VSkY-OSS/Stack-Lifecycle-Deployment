// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { ENGINE_NAMES, EngineBadge, EngineMark } from "@sld/ui/engine-badge";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Deployment } from "@/lib/sld";
import { ProviderTabs } from "./provider-tabs";

const d = (cloud: string) => ({ cloud }) as Deployment;
const DEPLOYS = [d("aws"), d("aws"), d("gcp")];

afterEach(cleanup);

describe("provider tabs", () => {
  it("shows each provider with deployments, with its count, and hides the empty ones", () => {
    render(<ProviderTabs active="" deploys={DEPLOYS} onSelect={() => {}} />);
    expect(screen.getByRole("button", { name: "AWS: 2 deployments" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Google Cloud: 1 deployment" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Azure/ })).toBeNull();
    expect(screen.getByRole("button", { name: /Todos: 3/ }).getAttribute("aria-pressed")).toBe("true");
  });

  it("shows every provider after +, and selecting one reports it", () => {
    const onSelect = vi.fn();
    render(<ProviderTabs active="gcp" deploys={DEPLOYS} onSelect={onSelect} />);
    fireEvent.click(screen.getByRole("button", { name: "Mostrar todos los proveedores" }));
    fireEvent.click(screen.getByRole("button", { name: "Kubernetes: 0 deployments" }));
    expect(onSelect).toHaveBeenCalledWith("kubernetes");
    const gcp = screen.getByRole("button", { name: "Google Cloud: 1 deployment" });
    expect(gcp.getAttribute("aria-pressed")).toBe("true");
  });
});

describe("engine badge", () => {
  it("names the engine and tags it for its colour; unknown reads as Terraform", () => {
    const { container } = render(
      <>
        <EngineBadge engine="pulumi" />
        <EngineBadge engine="cdk" />
        <EngineBadge engine="nope" />
      </>,
    );
    // The name is the badge's last child; the mark before it is aria-hidden art.
    const names = [...container.querySelectorAll("[data-engine]")].map((n) => [
      n.getAttribute("data-engine"),
      n.lastElementChild?.textContent,
    ]);
    expect(names).toEqual([
      ["pulumi", "Pulumi"],
      ["cdk", "CDK"],
      ["terraform", "Terraform"],
    ]);
  });
});

describe("engine marks", () => {
  it("draws every engine with its own art, hidden from assistive tech", () => {
    const { container } = render(
      <>
        {Object.keys(ENGINE_NAMES).map((engine) => (
          <EngineMark engine={engine} key={engine} />
        ))}
      </>,
    );
    const marks = [...container.children];
    expect(marks).toHaveLength(9);
    expect(marks.every((m) => m.getAttribute("aria-hidden") === "true" && m.querySelector("svg, img"))).toBe(true);
    // No two engines share a drawing (CloudFormation and CDK used to share the AWS logo).
    expect(new Set(marks.map((m) => m.innerHTML)).size).toBe(9);
  });
});
