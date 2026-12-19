import type { Messages } from "../types";

/** Appearance settings: presets, brand customisation and their checks. */
export const appearance: Messages["appearance"] = {
  title: "Apparence",
  intro: "L'apparence de kiboUp Cloudstack AI : un thème de départ et, par-dessus, votre marque.",
  shared: "Enregistré dans le workspace : tous les membres le voient.",
  readOnly:
    "Enregistré dans le workspace : tous les membres le voient. Seule une personne autorisée à le personnaliser peut le modifier (par défaut, les propriétaires).",
  tabs: {
    label: "Sections de configuration",
    general: "Général",
    appearance: "Apparence",
    projects: "{Terms}",
    terminology: "Terminologie",
    views: "Vue",
    language: "Langue",
  },
  theme: {
    title: "Thème",
    help: "Chaque personne choisit toujours le mode clair ou sombre ; vos couleurs et votre logo restent appliqués.",
    label: "Thème de l'interface",
    saved: "Thème appliqué.",
    sample: "Aa",
    presets: {
      volt: {
        name: "Volt",
        description: "Barre latérale bleu nuit, cartes aux angles arrondis et ombres douces.",
      },
      kiboup: { name: "kiboUP", description: "Monochrome avec barre de marque et accent violet." },
      minimal: {
        name: "Minimaliste",
        description: "Blanc et noir, angles droits, sans ornements.",
      },
      corporate: {
        name: "Corporate",
        description: "Sobre : fond écru, titres en serif et vert foncé.",
      },
      embudo: {
        name: "Embudo",
        description: "Celui de toujours de kiboUp Cloudstack AI : gris clair, encre noire et titres en serif.",
      },
    },
  },
  drawer: {
    open: "Personnaliser l’apparence",
    mascot: "Votre assistant",
    mascotHelp: "Son apparence n’appartient qu’à vous : celle des autres ne change pas.",
    saved: "Modifications enregistrées.",
    lookFailed: "Impossible d’enregistrer l’apparence de l’assistant. Réessayez.",
    discard: "Annuler les modifications",
  },
  brand: {
    title: "Personnalisation",
    logo: "Logo",
    noLogo: "Aucun logo",
    upload: "Importer",
    removeLogo: "Supprimer le logo",
    logoHelp:
      "Affiché dans la barre latérale à la place de la marque par défaut. PNG, JPEG ou WebP, 2 Mo maximum.",
    logoPreview: "Aperçu du logo",
    name: "Nom de la plateforme",
    namePlaceholder: "kiboUp Cloudstack AI",
    nameHelp: "Remplace « kiboUp Cloudstack AI » dans la barre latérale et dans l'onglet du navigateur.",
    colours: "Couleurs de marque",
    primary: "Couleur principale",
    accent: "Couleur d'accent",
    surfaces: "Fond et textes",
    surfacesHelp:
      "Appliquées en mode clair ; en mode sombre, le fond du thème est conservé.",
    background: "Couleur de fond",
    text: "Couleur du texte",
    custom: "Choisir une autre couleur",
    font: "Police",
    fontHelp: "La police de la barre latérale et des titres.",
    fonts: {
      theme: "Celle du thème",
      inter: "Inter",
      montserrat: "Montserrat",
      serif: "Source Serif",
      mono: "JetBrains Mono",
    },
    gradient: "Dégradé de la barre latérale",
    gradientHelp:
      "La couleur du texte de la barre s'ajuste seule au blanc ou au sombre pour rester lisible (WCAG AA).",
    gradientPresets: "Dégradés prédéfinis",
    gradientNone: "Celui du thème",
    gradientTop: "Haut",
    gradientBottom: "Bas",
    gradientOption: "De {top} à {bottom}",
    save: "Enregistrer",
    reset: "Rétablir les valeurs par défaut",
    saved: "Personnalisation enregistrée.",
    restored: "L'apparence du thème a été rétablie.",
    sidebarInk: "Texte de la barre ajusté en {ink} pour garder le contraste.",
    inkLight: "blanc",
    inkDark: "sombre",
    errors: {
      textContrast:
        "Le texte n'est pas lisible sur le fond ou les cartes (contraste inférieur à 4,5:1). Choisissez un texte plus foncé ou un fond plus clair.",
      sidebarContrast:
        "Aucune couleur de texte n'est lisible sur ce dégradé : les extrémités sont trop différentes. Rapprochez les deux teintes.",
      type: "Ce fichier n'est pas une image PNG, JPEG ou WebP.",
      size: "L'image dépasse 2 Mo.",
      decode: "Impossible de lire l'image. Essayez un autre fichier.",
      readOnly: "Vous n'êtes pas autorisé à modifier l'apparence de ce workspace.",
      failed: "Impossible d'enregistrer. Réessayez dans un instant.",
    },
  },
};
