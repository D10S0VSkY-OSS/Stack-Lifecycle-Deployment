import { describe, expect, it } from "vitest";
import type { StackFormSchema } from "../types";
import { addSection, coerce, placeField, removeSection, stepField, withUnassigned } from "./designer";

const FORM = {
  version: 1,
  customized: false,
  sections: [
    { id: "a", title: "A", fields: ["x", "y"] },
    { id: "b", title: "B", fields: ["z"] },
  ],
  fields: {},
} as unknown as StackFormSchema;

const order = (form: StackFormSchema) => form.sections.map((s) => `${s.id}:${s.fields.join(",")}`);

describe("designer operations", () => {
  it("places and steps fields across sections", () => {
    expect(order(placeField(FORM, "z", "a", 0))).toEqual(["a:z,x,y", "b:"]);
    expect(order(stepField(FORM, "x", 1))).toEqual(["a:y,x", "b:z"]);
    expect(order(stepField(FORM, "y", 1))).toEqual(["a:x", "b:y,z"]);
    expect(order(stepField(FORM, "x", -1))).toEqual(order(FORM));
  });

  it("adds sections with unique ids and never drops fields on removal", () => {
    const added = addSection(FORM, "New");
    expect(added.sections.at(-1)).toEqual({ id: "section-3", title: "New", fields: [] });
    expect(order(removeSection(FORM, "a", "Unassigned"))).toEqual(["b:z", "unassigned:x,y"]);
  });

  it("lists fields no section holds under Unassigned", () => {
    const auto = { ...FORM, sections: [], fields: { x: {}, y: {} } } as unknown as StackFormSchema;
    expect(order(withUnassigned(auto))).toEqual(["unassigned:x,y"]);
    const partial = { ...FORM, fields: { x: {}, y: {}, z: {}, w: {} } } as unknown as StackFormSchema;
    expect(order(withUnassigned(partial))).toEqual(["a:x,y", "b:z", "unassigned:w"]);
    expect(withUnassigned(FORM)).toBe(FORM);
  });

  it("coerces typed text by kind", () => {
    expect(coerce("number", "3")).toBe(3);
    expect(coerce("bool", "true")).toBe(true);
    expect(coerce("string", "eu")).toBe("eu");
  });
});
