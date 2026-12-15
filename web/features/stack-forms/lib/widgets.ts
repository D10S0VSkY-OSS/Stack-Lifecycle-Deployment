import type { Kind, Widget } from "../types";

/** Widgets that can edit each kind; mirrors the API's `WIDGETS` (first = default). */
export const WIDGETS: Record<Kind, readonly Widget[]> = {
  string: ["text", "select", "password", "textarea"],
  number: ["number", "select"],
  bool: ["toggle"],
  list: ["tags", "multiselect", "json"],
  map: ["keyvalue", "json"],
  object: ["group", "json"],
  object_list: ["rows", "json"],
  any: ["json"],
};

/** Widgets whose choices come from the field's `options`. */
export const NEEDS_OPTIONS: ReadonlySet<Widget> = new Set(["select", "multiselect"]);
