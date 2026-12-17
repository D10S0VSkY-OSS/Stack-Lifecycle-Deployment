import type { Messages } from "../types";

/** What a workspace calls its projects: presets and the Settings › Terminology screen. */
export const projectTerm: Messages["projectTerm"] = {
  /** Column headers and field labels. */
  label: "{Term}",
  labelPlural: "{Terms}",
  total: "{Terms}",
  pickOrAll: "— all, or one per {term} —",
  byTerm: "Deployments by {term}",
  budgetVsSpend: "Spend vs budget by {term}",
  newBudget: "New budget per {term}",
  picker: {
    all: "All {terms}",
    choose: "Choose {terms}",
    remove: "Remove {name}",
    none: "No matches",
  },
  presets: {
    project: { singular: "project", plural: "projects", gender: "m", example: "Payments, Public website" },
    application: { singular: "application", plural: "applications", gender: "m", example: "Checkout, Mobile app" },
    squad: { singular: "squad", plural: "squads", gender: "m", example: "Payments squad, Core squad" },
    team: { singular: "team", plural: "teams", gender: "m", example: "Platform, Data" },
    account: { singular: "account", plural: "accounts", gender: "m", example: "Acme client, Beta client" },
    service: { singular: "service", plural: "services", gender: "m", example: "Orders API, Billing" },
    product: { singular: "product", plural: "products", gender: "m", example: "Cloud, On-prem" },
  },
  settings: {
    title: "Terminology",
    intro: "Choose what this workspace calls the things that group stacks, deployments and permissions. It is only a label: the API still says «projects».",
    legend: "Entity name",
    custom: "Custom",
    customExample: "Type your own words",
    singular: "Singular",
    plural: "Plural",
    gender: "Gender",
    masculine: "Masculine",
    feminine: "Feminine",
    labelHint: "Up to 24 letters; spaces between words. Lowercase unless it is a proper noun.",
    invalid: "Check the singular and plural: letters and spaces only, up to 24.",
    preview: "Preview",
    previewNew: "New {term}",
    previewAll: "All {terms}",
    previewThe: "Delete the {term} «Payments»",
    save: "Save terminology",
    saved: "Saved.",
    failed: "Could not save. Only owners and administrators can change it.",
    readOnly: "Only owners and administrators can change the terminology.",
  },
  onboarding: {
    legend: "What do you call what each team deploys?",
    hint: "You can change it later in Settings › Terminology.",
  },
};
