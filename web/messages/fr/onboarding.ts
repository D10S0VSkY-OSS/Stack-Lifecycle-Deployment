import type { Messages } from "../types";

/** Sign-in and first steps of a new workspace. */
export const auth: Messages["auth"] = {
  title: "Stack Lifecycle Deployment",
  subtitle: "Connectez-vous avec votre compte de la plateforme",
  username: "Identifiant",
  password: "Mot de passe",
  submit: "Se connecter",
  or: "ou avec votre identifiant",
  continueWith: "Continuer avec {provider}",
  providers: { google: "Google", entra: "Microsoft" },
  errors: {
    invalid: "Identifiant ou mot de passe incorrect",
    throttled: "Trop de tentatives. Patientez un instant avant de réessayer.",
    sso: "Impossible de se connecter avec ce fournisseur. Réessayez.",
  },
};

export const onboarding: Messages["onboarding"] = {
  steps: "Étape {current} sur {total}",
  skip: "Ignorer pour l'instant",
  workspace: {
    title: "Créez votre workspace",
    intro:
      "Un workspace regroupe vos {terms}, vos comptes cloud et votre équipe. Vous pourrez inviter d'autres personnes plus tard.",
    name: "Nom",
    namePlaceholder: "Acme Platform",
    slug: "Identifiant",
    slugHint: "Apparaît dans les liens : /w/{slug}. Minuscules, chiffres et tirets.",
    create: "Créer le workspace",
    taken: "Cet identifiant est déjà utilisé. Essayez-en un autre.",
    failed: "Impossible de créer le workspace.",
  },
  cloud: {
    title: "Connectez vos comptes cloud",
    intro:
      "Connectez un fournisseur pour y déployer. Vous pouvez le faire maintenant ou plus tard depuis Fournisseurs.",
    connect: "Connecter",
    connectTo: "Connecter {name}",
    connected: "{count, plural, one {# compte connecté} other {# comptes connectés}}",
    start: "Aller au tableau de bord",
    cards: {
      aws: { name: "AWS", subtitle: "Amazon Web Services" },
      azure: { name: "Azure", subtitle: "Microsoft Azure" },
      gcp: { name: "Google Cloud", subtitle: "Google Cloud Platform" },
      custom: {
        name: "Personnalisé",
        subtitle: "Variables propres à votre outil IaC",
      },
      ssh: { name: "VPS (SSH)", subtitle: "Un serveur en SSH, avec sa clé d’hôte épinglée" },
      kubernetes: { name: "Kubernetes", subtitle: "Un cluster via son kubeconfig" },
    },
  },
  projects: {
    deleteNamed: "Supprimer {name}",
    deleteBody: "La suppression n’est possible que si rien ne l’utilise (déploiements, analyses, comptes cloud ou autres ressources).",
    inUse: "Suppression impossible : quelque chose l’utilise encore (déploiements, analyses, comptes cloud ou autres ressources).",
    deleteFailed: "La suppression a échoué.",
    intro: "Les {terms} séparent équipes ou produits. Les environnements partagés servent {gender, select, f {toutes les} other {tous les}} {terms} ; vous pouvez aussi en créer un pour {gender, select, f {une seule} other {un seul}} {term}.",
    list: "{Terms} et environnements",
    shared: "Partagés par {gender, select, f {toutes les} other {tous les}} {terms}",
    none: "Aucun environnement partagé pour l’instant.",
    empty: "Pas encore de {terms}.",
    newProject: "{gender, select, f {Nouvelle} other {Nouveau}} {term}",
    newEnvironment: "Nouvel environnement",
    envName: "Nom de l’environnement",
    envScope: "Pour",
    addEnvironment: "Ajouter un environnement",
    envTaken: "Cet environnement existe déjà ici.",
    envFailed: "Impossible de créer l’environnement.",
  },
  project: {
    title: "{gender, select, f {Créez votre première} other {Créez votre premier}} {term}",
    intro:
      "{gender, select, f {Les} other {Les}} {terms} séparent les équipes ou les produits. Les environnements sont partagés entre les {terms}.",
    name: "Nom {gender, select, f {de cette} other {de ce}} {term}",
    namePlaceholder: "Paiements",
    environments: "Environnements",
    addEnvironment: "Ajouter un environnement",
    removeEnvironment: "Retirer {name}",
    existing: "Vous avez déjà : {names}",
    create: "Créer {term}",
    failed: "Impossible de créer {gender, select, f {cette} other {ce}} {term}.",
    finish: "Aller au tableau de bord",
  },
};
