// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it } from "vitest";
import { Listbox, typeAhead } from "./listbox";

afterEach(cleanup);

const OPTIONS = [
  { value: "terraform", label: "Terraform" },
  { value: "tofu", label: "OpenTofu" },
  { value: "pulumi", label: "Pulumi" },
];

function Harness() {
  const [value, setValue] = useState("terraform");
  return (
    <>
      <label htmlFor="engine">Motor</label>
      <Listbox id="engine" onChange={setValue} options={OPTIONS} value={value} />
    </>
  );
}

describe("Listbox", () => {
  it("is a combobox named by its label, closed at first", () => {
    render(<Harness />);
    const box = screen.getByRole("combobox", { name: "Motor" });
    expect(box.getAttribute("aria-expanded")).toBe("false");
    expect(box.textContent).toContain("Terraform");
  });

  it("opens with ArrowDown, moves, and selects with Enter", () => {
    render(<Harness />);
    const box = screen.getByRole("combobox", { name: "Motor" });
    fireEvent.keyDown(box, { key: "ArrowDown" });
    expect(box.getAttribute("aria-expanded")).toBe("true");
    fireEvent.keyDown(box, { key: "End" });
    expect(box.getAttribute("aria-activedescendant")).toBe("engine-list-2");
    fireEvent.keyDown(box, { key: "Enter" });
    expect(box.getAttribute("aria-expanded")).toBe("false");
    expect(box.textContent).toContain("Pulumi");
  });

  it("closes on Escape without changing the value", () => {
    render(<Harness />);
    const box = screen.getByRole("combobox", { name: "Motor" });
    fireEvent.keyDown(box, { key: "ArrowDown" });
    fireEvent.keyDown(box, { key: "ArrowDown" });
    fireEvent.keyDown(box, { key: "Escape" });
    expect(box.textContent).toContain("Terraform");
  });

  it("picks an option with the mouse", () => {
    render(<Harness />);
    fireEvent.click(screen.getByRole("combobox", { name: "Motor" }));
    fireEvent.mouseDown(screen.getByRole("option", { name: "OpenTofu" }));
    expect(screen.getByRole("combobox").textContent).toContain("OpenTofu");
  });

  it("type-ahead finds the next label starting with the letter", () => {
    expect(typeAhead(OPTIONS, "p", 0)).toBe(2);
    expect(typeAhead(OPTIONS, "x", 1)).toBe(1);
  });
});
