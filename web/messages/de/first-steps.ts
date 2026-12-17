/** German copy of a new install's administrator and its guided first steps. */
export const setup = {
  title: "Erstelle deinen Administrator",
  intro: "Diese Installation ist neu. Diesem Konto gehört alles; weitere Personen kannst du später einladen.",
  username: "Benutzername",
  usernameHelp: "3 bis 12 Buchstaben, Ziffern, Binde- oder Unterstriche. Beginnt mit einem Buchstaben.",
  password: "Passwort",
  passwordHelp: "Mindestens 8 Zeichen, mit Großbuchstabe, Zahl und Sonderzeichen.",
  confirm: "Passwort wiederholen",
  code: "Einrichtungscode",
  codeHelp: "Ein Befehl auf dem Server zeigt ihn dir: siehe „Erste Schritte“ in der Dokumentation.",
  submit: "Erstellen und anmelden",
  creating: "Wird erstellt…",
  errors: {
    mismatch: "Die Passwörter stimmen nicht überein.",
    weak: "Das Passwort erfüllt die Anforderungen nicht.",
    code: "Der Einrichtungscode ist falsch.",
    taken: "Es gibt bereits einen Administrator. Melde dich an.",
    failed: "Erstellen fehlgeschlagen. Prüfe den Benutzernamen und versuche es erneut.",
  },
};

export const firstSteps = {
  later: "Zum Dashboard",
  next: "Weiter",
  done: "erledigt",
  model: "Meinen KI-Assistenten verbinden",
  modelTitle: "Dein KI-Assistent (optional)",
  reminder: "Noch {count, plural, one {# Schritt} other {# Schritte}} bis zum ersten Deployment.",
  continue: "Fortfahren",
  hide: "Ausblenden",
  steps: {
    project: {
      label: "{Term}",
      title: "Hallo! Ich bin dein Kiboop",
      text: "In fünf Schritten zum ersten Deployment. Beginne mit dem Namen deines Vorhabens.",
    },
    git: {
      label: "Git",
      title: "Wo liegt dein Code?",
      text: "Optional. Nötig für private Repositorys und um neue Anwendungen zu erstellen.",
    },
    cloud: {
      label: "Cloud",
      title: "Verbinde eine Cloud",
      text: "Dort entsteht deine Infrastruktur. Schlüssel werden verschlüsselt und nie wieder angezeigt.",
    },
    stack: {
      label: "Stack",
      title: "Wähle, was bereitgestellt wird",
      text: "Beginne mit einer Vorlage oder deinem eigenen Repository.",
    },
    deploy: {
      label: "Bereitstellen",
      title: "Letzter Schritt: bereitstellen",
      text: "Zuerst siehst du den Plan. Ohne deine Zustimmung wird nichts erstellt.",
    },
  },
  git: {
    host: "Git-Anbieter",
    token: "Zugriffstoken",
    connect: "Verbinden",
    skip: "Mein Code ist öffentlich, überspringen",
    connected: "Git ist bereits verbunden.",
    help: {
      github: "Auf GitHub: Settings → Developer settings → Tokens. Rechte: repo und workflow.",
      gitlab: "Auf GitLab: Preferences → Access tokens. Recht: read_repository.",
    },
  },
  cloud: {
    skip: "Vorerst überspringen",
  },
  stack: {
    use: "Diesen verwenden",
    own: "Mein eigenes Repository",
    ownText: "Terraform, Helm und mehr, aus jedem Git-Repository.",
    ownAction: "Repository einbinden",
  },
  deploy: {
    noStack: "Zuerst wird ein Stack benötigt.",
    pickStack: "Stack auswählen",
    action: "Bereitstellen",
  },
};
