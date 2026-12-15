import type { Messages } from "../types";

/** German copy of the UI language: the account menu, the sign-in page and Settings › Language. */
export const language: Messages["language"] = {
  label: "Sprache",
  menu: "Sprache der Oberfläche",
  failed: "Die Sprache konnte nicht gespeichert werden.",
  settings: {
    title: "Sprache",
    intro:
      "Die Sprache, die jedes Mitglied dieses Workspace sieht, außer man wählt im Kontomenü eine eigene.",
    legend: "Standardsprache",
    browser: "Die des Browsers jeder Person",
    save: "Sprache speichern",
    saved: "Gespeichert.",
    failed:
      "Konnte nicht gespeichert werden. Nur Eigentümer und Administratoren können sie ändern.",
  },
};
