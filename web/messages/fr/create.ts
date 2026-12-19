/** "Crear con Kiboop": plain words only, people here may not be technical. */
export const create = {
  title: "Créer avec Kiboop",
  subtitle:
    "Dites avec vos mots ce dont vous avez besoin. Kiboop le prépare et vous décidez de le créer ou non.",
  how: "Comment ça marche",
  promise: "Rien n’est créé, modifié ni supprimé sans qu’une personne appuie sur le bouton.",
  progress: "Progression",
  official: "officiel",
  seeChange: "Voir la modification enregistrée",
  openResult: "Voir ce qui a été créé",
  following: "En préparation : {what}. Suivez les étapes à côté.",
  steps: {
    understand: {
      now: "Comprendre votre besoin",
      done: "Compris",
    },
    pieces: {
      now: "Choisir les éléments",
      done: "Éléments choisis",
    },
    design: {
      now: "Vérifier la conception",
      done: "Conception vérifiée",
    },
    save: {
      now: "L’enregistrer dans le dépôt",
      done: "Enregistré dans le dépôt",
    },
    plan: {
      now: "Calculer les changements",
      done: "Changements calculés",
    },
    approve: {
      now: "Votre décision",
      done: "Approuvé",
    },
    create: {
      now: "Le créer",
      done: "Créé et en service",
    },
  },
  states: {
    done: "terminé",
    running: "en cours",
    waiting: "vous attend",
    failed: "échec",
    todo: "à faire",
  },
  review: {
    accountProject: "Vide : celui du compte connecté",
    notOfficial:
      "Il utilise des éléments de votre propre dépôt, non officiels. Jetez-y un œil avant de continuer.",
    go: "Continuer",
    safe: "Cela l’enregistre et calcule ce qui changerait. Rien n’est encore créé.",
  },
  changes: {
    none: "Rien à changer",
    add: "{count, plural, one {# élément sera créé} other {# éléments seront créés}}",
    change: "{count, plural, one {# sera modifié} other {# seront modifiés}}",
    destroy: "{count, plural, one {# sera supprimé} other {# seront supprimés}}",
    cost: "environ {amount} par mois",
    usage: "le coût dépend de l’usage",
    noCost: "sans estimation de coût",
  },
  approve: {
    someoneElse: "Une personne autorisée doit l’approuver. Ensuite, tout reprendra ici.",
    where:
      "« {name} » sera créé dans {project}, environnement {environment}. Ce sera enregistré à votre nom.",
    create: "Créer maintenant",
    open: "Voir le déploiement",
  },
  failed: {
    run: "Cette étape ne s’est pas bien terminée. Rien n’est perdu.",
    retry: "Réessayer",
    ask: "Demander à Kiboop",
    askPrompt:
      "Le déploiement « {name} » a échoué (tâche {task}). Donne-moi la cause en une ligne et propose la correction.",
    askSavePrompt:
      "La proposition n’a pas pu être enregistrée : « {reason} ». Explique-moi le problème et comment le résoudre.",
  },
  details: {
    title: "Voir les détails techniques",
  },
  repo: {
    missing: "Choisissez d’abord le dépôt où enregistrer les nouveaux stacks.",
    label: "Dépôt des nouveaux stacks",
    save: "Enregistrer",
    hint: "Il doit exister et avoir au moins un commit. Il faut une intégration avec droit d’écriture :",
    integrations: "voir les intégrations",
    askAdmin:
      "Demandez à la personne qui gère le workspace de choisir le dépôt des nouveaux stacks.",
    savedIn: "Enregistré dans {repo}.",
    change: "Changer",
  },
  ideas: {
    files: {
      label: "Stocker des fichiers",
      prompt: "J’ai besoin d’un endroit sûr pour stocker des fichiers.",
    },
    network: {
      label: "Un réseau privé",
      prompt: "J’ai besoin d’un réseau privé pour mon équipe.",
    },
    database: {
      label: "Une base de données",
      prompt: "J’ai besoin d’une petite base de données.",
    },
    web: {
      label: "Publier un site",
      prompt: "Je veux publier une application web en conteneurs.",
    },
  },
};
