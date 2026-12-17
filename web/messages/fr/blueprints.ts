import type { Messages } from "../types";

/** French copy of the blueprints gallery. `creates` holds one item per line. */
export const blueprints: Messages["blueprints"] = {
  title: "Blueprints",
  description: "Partez d’éléments prêts à déployer, fournis par la plateforme et par votre équipe.",
  search: "Rechercher des blueprints",
  filters: "Filtres",
  clearFilters: "Effacer les filtres",
  emptyTitle: "Aucun blueprint ne correspond",
  emptyText: "Essayez un autre texte ou effacez les filtres.",
  notFound: "Ce blueprint n’existe pas ou vous ne pouvez pas le voir.",
  viewCode: "Voir le code",
  viewStack: "Voir la stack",
  adding: "Ajout…",
  addFailed: "Impossible de l’ajouter. Vérifiez que la plateforme peut joindre github.com.",
  creates: "Ce qu’il crée",
  bills: "Créé dans votre compte et facturé par votre fournisseur. Vous verrez le plan avant d’appliquer.",
  facets: { source: "Origine", provider: "Fournisseur", engine: "Moteur" },
  sources: { app: "Nouvelle application", team: "De votre équipe", starter: "De la plateforme", workflow: "Workflow" },
  appCreates: "Un dépôt privé dans votre GitHub, avec le code, l’infrastructure et le déploiement automatique\nUn service Cloud Run qui descend à zéro sans trafic\nUn registre pour ses images\nL’accès de ce dépôt à Google, sans clé enregistrée",
  newApp: {
    notConnected: "Aucun GitHub n’est connecté ici. Ajoutez-le dans Intégrations.",
    title: "Créer une application",
    create: "Créer l’application",
    creating: "Création du dépôt…",
    name: "Nom",
    nameHelp: "Ce sera le nom du dépôt. Minuscules, chiffres et tirets ; commence par une lettre.",
    owner: "Organisation GitHub",
    ownerHelp: "Vide : le compte du jeton.",
    project: "{Term}",
    everyProject: "{gender, select, f {Toutes les} other {Tous les}} {terms}",
    token: "Utilise le jeton GitHub de vos intégrations. Il doit pouvoir créer des dépôts et des workflows.",
    integrations: "Voir les intégrations",
  },
  apps: {
    nextjs: { name: "Site Next.js", text: "Un site en React, prêt à évoluer." },
    fastapi: { name: "API en Python", text: "Une API avec FastAPI et sa documentation." },
    node_api: { name: "API en Node", text: "Une petite API sans dépendances." },
    static_site: { name: "Pages statiques", text: "Du HTML servi par nginx." },
  },
  starters: {
    aws_static_site: {
      name: "Site statique",
      text: "Des pages dans un bucket privé, servies en HTTPS par CloudFront.",
      creates: "Un bucket S3 privé et chiffré, avec une première page\nUne distribution CloudFront en HTTPS\nL’autorisation pour que seule cette distribution lise le bucket",
    },
    gcp_web_service: {
      name: "Service web",
      text: "Votre conteneur sur Cloud Run, qui descend à zéro sans trafic.",
      creates: "Un service Cloud Run avec l’image de votre choix\nUne mise à l’échelle de zéro au maximum indiqué\nUn accès public seulement si vous l’activez",
    },
    k8s_web_app: {
      name: "Application web",
      text: "Un conteneur en plusieurs copies derrière un Service.",
      creates: "Un Deployment en plusieurs copies, sans droits d’administrateur\nUn Service dans le cluster, sur le port 80",
    },
    aws_private_bucket: {
      name: "Bucket privé",
      text: "Un bucket S3 chiffré, avec versions et sans accès public.",
      creates: "Un bucket S3 avec chiffrement et versions\nLe blocage de tout accès public",
    },
    azure_storage: {
      name: "Stockage",
      text: "Un compte de stockage fermé, avec un conteneur privé.",
      creates: "Un groupe de ressources\nUn compte de stockage avec versions, ouvert aux seules adresses indiquées\nUn conteneur privé",
    },
  },
};
