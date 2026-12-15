import type { FormField, FormSection, Kind, StackFormSchema } from "../types";

export const UNASSIGNED = "unassigned";

const withSections = (form: StackFormSchema, sections: FormSection[]): StackFormSchema => ({ ...form, sections });
const without = (sections: FormSection[], name: string) =>
  sections.map((s) => ({ ...s, fields: s.fields.filter((f) => f !== name) }));

/** Puts `name` at `index` of section `sectionId` (end when no index). */
export function placeField(form: StackFormSchema, name: string, sectionId: string, index?: number): StackFormSchema {
  const sections = without(form.sections, name).map((s) => {
    if (s.id !== sectionId) return s;
    const fields = [...s.fields];
    fields.splice(index ?? fields.length, 0, name);
    return { ...s, fields };
  });
  return withSections(form, sections);
}

/** Moves a field one step up or down, crossing into the neighbour section at the edges. */
export function stepField(form: StackFormSchema, name: string, step: -1 | 1): StackFormSchema {
  const at = form.sections.findIndex((s) => s.fields.includes(name));
  const section = form.sections[at];
  if (!section) return form;
  const index = section.fields.indexOf(name) + step;
  if (index >= 0 && index < section.fields.length) return placeField(form, name, section.id, index);
  const neighbour = form.sections[at + step];
  if (!neighbour) return form;
  return placeField(form, name, neighbour.id, step === 1 ? 0 : neighbour.fields.length);
}

/** A fresh section id that does not clash with the existing ones. */
export function addSection(form: StackFormSchema, title: string): StackFormSchema {
  const taken = new Set(form.sections.map((s) => s.id));
  let n = form.sections.length + 1;
  while (taken.has(`section-${n}`)) n += 1;
  return withSections(form, [...form.sections, { id: `section-${n}`, title, fields: [] }]);
}

export function renameSection(form: StackFormSchema, id: string, title: string): StackFormSchema {
  return withSections(form, form.sections.map((s) => (s.id === id ? { ...s, title } : s)));
}

/** Removing a section never loses fields: they go to Unassigned. */
export function removeSection(form: StackFormSchema, id: string, unassignedTitle: string): StackFormSchema {
  const gone = form.sections.find((s) => s.id === id);
  if (!gone) return form;
  const rest = form.sections.filter((s) => s.id !== id);
  const hasUnassigned = rest.some((s) => s.id === UNASSIGNED);
  const base = hasUnassigned ? rest : [...rest, { id: UNASSIGNED, title: unassignedTitle, fields: [] }];
  return withSections(form, base.map((s) => (s.id === UNASSIGNED ? { ...s, fields: [...s.fields, ...gone.fields] } : s)));
}

/** Fields no section holds go to Unassigned (the API's own title), so the designer lists every variable. */
export function withUnassigned(form: StackFormSchema): StackFormSchema {
  const placed = new Set(form.sections.flatMap((s) => s.fields));
  const loose = Object.keys(form.fields).filter((name) => !placed.has(name));
  if (!loose.length) return form;
  const base = form.sections.some((s) => s.id === UNASSIGNED)
    ? form.sections
    : [...form.sections, { id: UNASSIGNED, title: "Unassigned", fields: [] }];
  return withSections(form, base.map((s) => (s.id === UNASSIGNED ? { ...s, fields: [...s.fields, ...loose] } : s)));
}

export function updateField(form: StackFormSchema, name: string, patch: Partial<FormField>): StackFormSchema {
  const field = form.fields[name];
  return field ? { ...form, fields: { ...form.fields, [name]: { ...field, ...patch } } } : form;
}

const COERCE: Partial<Record<Kind, (text: string) => unknown>> = {
  number: (text) => (text.trim() === "" ? "" : Number(text)),
  bool: (text) => text === "true",
};

/** Text typed in the designer as a value of the field's kind. */
export const coerce = (kind: Kind, text: string): unknown => (COERCE[kind] ?? String)(text);

/** The body of PUT /form: the API keeps only the editable keys. */
export const toSaveBody = (form: StackFormSchema) => ({ sections: form.sections, fields: form.fields });
