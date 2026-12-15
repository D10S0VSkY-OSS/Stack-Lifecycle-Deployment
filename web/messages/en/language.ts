import type { Messages } from "../types";

/** The UI language: the account menu, the sign-in page and Settings › Language. */
export const language: Messages["language"] = {
  label: "Language",
  menu: "Interface language",
  failed: "Could not save the language.",
  settings: {
    title: "Language",
    intro:
      "The language each member of this workspace sees, unless they choose their own in the account menu.",
    legend: "Default language",
    browser: "Each person's browser language",
    save: "Save language",
    saved: "Saved.",
    failed: "Could not save. Only owners and administrators can change it.",
  },
};
