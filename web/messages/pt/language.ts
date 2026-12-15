import type { Messages } from "../types";

/** The UI language: the account menu, the sign-in page and Definições › Idioma. */
export const language: Messages["language"] = {
  label: "Idioma",
  menu: "Idioma da interface",
  failed: "Não foi possível guardar o idioma.",
  settings: {
    title: "Idioma",
    intro:
      "O idioma que cada membro vê neste workspace, exceto se tiver escolhido o seu no menu da conta.",
    legend: "Idioma predefinido",
    browser: "O do navegador de cada pessoa",
    save: "Guardar idioma",
    saved: "Guardado.",
    failed: "Não foi possível guardar. Só os proprietários e administradores o podem alterar.",
  },
};
