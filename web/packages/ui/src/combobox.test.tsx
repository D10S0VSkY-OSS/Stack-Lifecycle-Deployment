// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it } from "vitest";
import { Combobox, groupsOf, visibleOptions } from "./combobox";

afterEach(cleanup);

const OPTIONS = [
  { value: "main", group: "Branches", hint: "default" },
  { value: "dev", group: "Branches" },
  { value: "v1.0.0", group: "Tags" },
];

function Harness() {
  const [value, setValue] = useState("main");
  return (
    <>
      <label htmlFor="ref">Rama</label>
      <Combobox id="ref" onChange={setValue} options={OPTIONS} value={value} />
      <output>{value}</output>
    </>
  );
}

describe("Combobox", () => {
  it("filters only once the user types", () => {
    expect(visibleOptions(OPTIONS, null)).toHaveLength(3);
    expect(visibleOptions(OPTIONS, "V1").map((o) => o.value)).toEqual(["v1.0.0"]);
  });

  it("groups in first-seen order", () => {
    expect(groupsOf(OPTIONS).map(([g, m]) => [g, m.length])).toEqual([["Branches", 2], ["Tags", 1]]);
  });

  it("opens grouped suggestions and picks one with the keyboard", () => {
    render(<Harness />);
    const box = screen.getByRole("combobox", { name: "Rama" });
    fireEvent.keyDown(box, { key: "ArrowDown" });
    expect(box.getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByRole("group", { name: "Tags" })).toBeTruthy();
    fireEvent.keyDown(box, { key: "ArrowDown" });
    fireEvent.keyDown(box, { key: "Enter" });
    expect(screen.getByRole("status").textContent).toBe("dev");
  });

  it("keeps free text", () => {
    render(<Harness />);
    const box = screen.getByRole("combobox", { name: "Rama" });
    fireEvent.change(box, { target: { value: "feature/x" } });
    expect((box as HTMLInputElement).value).toBe("feature/x");
    expect(box.getAttribute("aria-expanded")).toBe("false"); // nothing matches
  });
});
