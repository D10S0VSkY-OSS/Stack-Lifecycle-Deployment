import type { Messages } from "../types";

/** German copy of what a workspace calls its projects: presets and the Settings › Terminology screen. */
export const projectTerm: Messages["projectTerm"] = {
  /** Column headers and field labels. */
  label: "{Term}",
  labelPlural: "{Terms}",
  total: "{Terms}",
  pickOrAll: "— alle oder je {term} —",
  byTerm: "Deployments nach {term}",
  budgetVsSpend: "Ausgaben vs. Budget nach {term}",
  newBudget: "Neues Budget für {term}",
  picker: {
    all: "Alle {terms}",
    choose: "{terms} auswählen",
    remove: "{name} entfernen",
    none: "Keine Treffer",
  },
  presets: {
    project: { singular: "Projekt", plural: "Projekte", gender: "n", example: "Zahlungen, Öffentliche Website" },
    application: { singular: "Anwendung", plural: "Anwendungen", gender: "f", example: "Checkout, Mobile App" },
    squad: { singular: "Squad", plural: "Squads", gender: "n", example: "Squad Zahlungen, Squad Core" },
    team: { singular: "Team", plural: "Teams", gender: "n", example: "Plattform, Daten" },
    account: { singular: "Konto", plural: "Konten", gender: "n", example: "Kunde Acme, Kunde Beta" },
    service: { singular: "Service", plural: "Services", gender: "m", example: "Bestell-API, Abrechnung" },
    product: { singular: "Produkt", plural: "Produkte", gender: "n", example: "Cloud, On-Premises" },
  },
  settings: {
    title: "Terminologie",
    intro:
      "Wähl, wie dieser Workspace die Einheit nennt, die Stacks, Deployments und Berechtigungen zusammenfasst. Es ist nur ein Name: die API heißt weiterhin „projects“.",
    legend: "Name der Einheit",
    custom: "Benutzerdefiniert",
    customExample: "Schreib deine eigenen Wörter",
    singular: "Singular",
    plural: "Plural",
    gender: "Genus",
    masculine: "Maskulin (der, neu)",
    feminine: "Feminin (die, neue)",
    labelHint:
      "Bis zu 24 Buchstaben; Leerzeichen zwischen Wörtern. Kleingeschrieben, außer bei Eigennamen.",
    invalid: "Prüf Singular und Plural: nur Buchstaben und Leerzeichen, bis zu 24.",
    preview: "So wird es angezeigt",
    previewNew: "{gender, select, f {Neue} n {Neues} other {Neuer}} {term}",
    previewAll: "Alle {terms}",
    previewThe: "{gender, select, f {Die} n {Das} other {Den}} {term} „Zahlungen“ löschen",
    save: "Terminologie speichern",
    saved: "Gespeichert.",
    failed: "Konnte nicht gespeichert werden. Nur Eigentümer und Administratoren können sie ändern.",
    readOnly: "Nur Eigentümer und Administratoren können die Terminologie ändern.",
  },
  onboarding: {
    legend: "Wie nennst du das, was jedes Team bereitstellt?",
    hint: "Du kannst es später unter Einstellungen › Terminologie ändern.",
  },
};
