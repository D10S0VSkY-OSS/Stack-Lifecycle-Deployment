/** French copy of a new install's administrator and its guided first steps. */
export const setup = {
  title: "Créez votre administrateur",
  intro: "Cette installation est neuve. Ce compte sera propriétaire de tout ; vous pourrez inviter d'autres personnes ensuite.",
  username: "Nom d'utilisateur",
  usernameHelp: "De 3 à 12 lettres, chiffres, tirets ou traits bas. Commence par une lettre.",
  password: "Mot de passe",
  passwordHelp: "Au moins 8 caractères, dont une majuscule, un chiffre et un symbole.",
  confirm: "Répétez le mot de passe",
  code: "Code d'installation",
  codeHelp: "Une commande sur le serveur vous le donne : voir « Premiers pas » dans la documentation.",
  submit: "Créer et se connecter",
  creating: "Création…",
  errors: {
    mismatch: "Les mots de passe ne correspondent pas.",
    weak: "Le mot de passe ne respecte pas les exigences.",
    code: "Le code d'installation est incorrect.",
    taken: "Un administrateur existe déjà. Connectez-vous.",
    failed: "Création impossible. Vérifiez le nom d'utilisateur et réessayez.",
  },
};

export const firstSteps = {
  later: "Aller au tableau de bord",
  next: "Suivant",
  done: "fait",
  model: "Connecter mon assistant IA",
  modelTitle: "Votre assistant IA (facultatif)",
  reminder: "{count, plural, one {Il reste # étape} other {Il reste # étapes}} avant votre premier déploiement.",
  continue: "Continuer",
  hide: "Masquer",
  steps: {
    project: {
      label: "{Term}",
      title: "Bonjour ! Je suis votre Kiboop",
      text: "Cinq étapes jusqu'à votre premier déploiement. Commencez par le nom de ce que vous allez construire.",
    },
    git: {
      label: "Git",
      title: "Où est votre code ?",
      text: "Facultatif. Nécessaire pour les dépôts privés et pour créer de nouvelles applications.",
    },
    cloud: {
      label: "Cloud",
      title: "Connectez un cloud",
      text: "Votre infrastructure y sera créée. Les clés sont chiffrées et ne sont plus jamais affichées.",
    },
    stack: {
      label: "Stack",
      title: "Choisissez quoi déployer",
      text: "Partez d'un modèle prêt à l'emploi ou apportez votre dépôt.",
    },
    deploy: {
      label: "Déployer",
      title: "Dernière étape : déployez",
      text: "Vous verrez d'abord le plan. Rien n'est créé sans votre accord.",
    },
  },
  git: {
    host: "Fournisseur Git",
    token: "Jeton d'accès",
    connect: "Connecter",
    skip: "Mon code est public, passer",
    connected: "Git est déjà connecté.",
    help: {
      github: "Sur GitHub : Settings → Developer settings → Tokens. Droits : repo et workflow.",
      gitlab: "Sur GitLab : Preferences → Access tokens. Droit : read_repository.",
    },
  },
  cloud: {
    skip: "Passer pour l'instant",
  },
  stack: {
    use: "Utiliser celui-ci",
    own: "Mon propre dépôt",
    ownText: "Terraform, Helm et plus, depuis n'importe quel dépôt Git.",
    ownAction: "Apporter mon dépôt",
  },
  deploy: {
    noStack: "Il faut d'abord un stack.",
    pickStack: "Choisir un stack",
    action: "Déployer",
  },
};
