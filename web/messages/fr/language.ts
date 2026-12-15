import type { Messages } from "../types";

/** The UI language: the account menu, the sign-in page and Configuration › Langue. */
export const language: Messages["language"] = {
  label: "Langue",
  menu: "Langue de l'interface",
  failed: "Impossible d'enregistrer la langue.",
  settings: {
    title: "Langue",
    intro:
      "La langue affichée à chaque membre de ce workspace, sauf si la personne choisit la sienne dans le menu de son compte.",
    legend: "Langue par défaut",
    browser: "Celle du navigateur de chacun",
    save: "Enregistrer la langue",
    saved: "Enregistré.",
    failed:
      "Impossible d'enregistrer. Seuls les propriétaires et les administrateurs peuvent la modifier.",
  },
};
