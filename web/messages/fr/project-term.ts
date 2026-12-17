import type { Messages } from "../types";

/** What a workspace calls its projects: presets and the Configuration › Terminologie screen. */
export const projectTerm: Messages["projectTerm"] = {
  /** Column headers and field labels. */
  label: "{Term}",
  labelPlural: "{Terms}",
  total: "{Terms}",
  pickOrAll: "— tous, ou détail par {term} —",
  byTerm: "Déploiements par {term}",
  budgetVsSpend: "Dépense par rapport au budget, par {term}",
  newBudget: "Nouveau budget par {term}",
  picker: {
    all: "{gender, select, f {Toutes les} other {Tous les}} {terms}",
    choose: "Choisir des {terms}",
    remove: "Retirer {name}",
    none: "Aucun résultat",
  },
  presets: {
    project: { singular: "projet", plural: "projets", gender: "m", example: "Paiements, Site public" },
    application: {
      singular: "application",
      plural: "applications",
      gender: "f",
      example: "Caisse, Appli mobile",
    },
    squad: { singular: "squad", plural: "squads", gender: "f", example: "Squad Paiements, Squad Core" },
    team: { singular: "équipe", plural: "équipes", gender: "f", example: "Plateforme, Données" },
    account: { singular: "compte", plural: "comptes", gender: "m", example: "Client Acme, Client Bêta" },
    service: {
      singular: "service",
      plural: "services",
      gender: "m",
      example: "API de commandes, Facturation",
    },
    product: { singular: "produit", plural: "produits", gender: "m", example: "Cloud, Sur site" },
  },
  settings: {
    title: "Terminologie",
    intro:
      "Choisissez le nom donné dans ce workspace à ce qui regroupe stacks, déploiements et permissions. Ce n'est qu'une étiquette : l'API continue d'utiliser « projects ».",
    legend: "Nom de l'entité",
    custom: "Personnalisé",
    customExample: "Saisissez vos propres mots",
    singular: "Singulier",
    plural: "Pluriel",
    gender: "Genre",
    masculine: "Masculin (le, nouveau)",
    feminine: "Féminin (la, nouvelle)",
    labelHint:
      "Jusqu'à 24 lettres ; espaces entre les mots. En minuscules, sauf nom propre.",
    invalid: "Vérifiez le singulier et le pluriel : lettres et espaces uniquement, 24 caractères maximum.",
    preview: "Aperçu",
    previewNew: "{gender, select, f {Nouvelle} other {Nouveau}} {term}",
    previewAll: "{gender, select, f {Toutes les} other {Tous les}} {terms}",
    previewThe: "Supprimer {gender, select, f {cette} other {ce}} {term} « Paiements »",
    save: "Enregistrer la terminologie",
    saved: "Enregistré.",
    failed:
      "Impossible d'enregistrer. Seuls les propriétaires et les administrateurs peuvent la modifier.",
    readOnly: "Seuls les propriétaires et les administrateurs peuvent modifier la terminologie.",
  },
  onboarding: {
    legend: "Comment appelez-vous ce que chaque équipe déploie ?",
    hint: "Vous pourrez le modifier plus tard dans Configuration › Terminologie.",
  },
};
