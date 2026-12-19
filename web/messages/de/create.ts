/** "Crear con Kiboop": plain words only, people here may not be technical. */
export const create = {
  title: "Mit Kiboop erstellen",
  subtitle:
    "Sag mit deinen Worten, was du brauchst. Kiboop bereitet es vor, und du entscheidest, ob es erstellt wird.",
  how: "So funktioniert es",
  promise: "Nichts wird erstellt, geändert oder gelöscht, bevor ein Mensch den Knopf drückt.",
  progress: "Fortschritt",
  official: "offiziell",
  seeChange: "Gespeicherte Änderung ansehen",
  openResult: "Ansehen, was erstellt wurde",
  following: "In Vorbereitung: {what}. Die Schritte stehen daneben.",
  steps: {
    understand: {
      now: "Verstehen, was du brauchst",
      done: "Verstanden",
    },
    pieces: {
      now: "Bausteine auswählen",
      done: "Bausteine ausgewählt",
    },
    design: {
      now: "Entwurf prüfen",
      done: "Entwurf geprüft",
    },
    save: {
      now: "Im Repository speichern",
      done: "Im Repository gespeichert",
    },
    plan: {
      now: "Änderungen berechnen",
      done: "Änderungen berechnet",
    },
    approve: {
      now: "Deine Entscheidung",
      done: "Freigegeben",
    },
    create: {
      now: "Erstellen",
      done: "Erstellt und in Betrieb",
    },
  },
  states: {
    done: "fertig",
    running: "läuft",
    waiting: "wartet auf dich",
    failed: "fehlgeschlagen",
    todo: "offen",
  },
  review: {
    accountProject: "Leer: das des verbundenen Kontos",
    notOfficial:
      "Es nutzt Bausteine aus eurem eigenen Repository, keine offiziellen. Sieh sie dir vorher an.",
    go: "Weiter",
    safe: "Das speichert nur und berechnet, was sich ändern würde. Es wird noch nichts erstellt.",
  },
  changes: {
    none: "Nichts zu ändern",
    add: "{count, plural, one {# Ding wird erstellt} other {# Dinge werden erstellt}}",
    change: "{count, plural, one {# wird geändert} other {# werden geändert}}",
    destroy: "{count, plural, one {# wird gelöscht} other {# werden gelöscht}}",
    cost: "etwa {amount} im Monat",
    usage: "die Kosten hängen von der Nutzung ab",
    noCost: "keine Kostenschätzung",
  },
  approve: {
    someoneElse: "Jemand mit Berechtigung muss es freigeben. Danach geht es hier weiter.",
    where:
      "„{name}“ wird in {project}, Umgebung {environment}, erstellt. Es wird unter deinem Namen protokolliert.",
    create: "Jetzt erstellen",
    open: "Deployment ansehen",
  },
  failed: {
    run: "Dieser Schritt ist nicht gut ausgegangen. Es ist nichts verloren.",
    retry: "Erneut versuchen",
    ask: "Kiboop fragen",
    askPrompt:
      "Das Deployment „{name}“ ist fehlgeschlagen (Task {task}). Nenne mir die Ursache in einer Zeile und schlage die Korrektur vor.",
    askSavePrompt:
      "Der Vorschlag konnte nicht gespeichert werden: „{reason}“. Erkläre mir das Problem und die Lösung.",
  },
  details: {
    title: "Technische Details ansehen",
  },
  repo: {
    missing: "Wähle zuerst das Repository, in dem neue Stacks gespeichert werden.",
    label: "Repository für neue Stacks",
    save: "Speichern",
    hint: "Es muss existieren und mindestens einen Commit haben. Nötig ist eine Integration mit Schreibrecht:",
    integrations: "Integrationen ansehen",
    askAdmin: "Bitte die Workspace-Verwaltung, das Repository für neue Stacks zu wählen.",
    savedIn: "Gespeichert in {repo}.",
    change: "Ändern",
  },
  ideas: {
    files: {
      label: "Dateien speichern",
      prompt: "Ich brauche einen sicheren Ort für Dateien.",
    },
    network: {
      label: "Ein privates Netz",
      prompt: "Ich brauche ein privates Netz für mein Team.",
    },
    database: {
      label: "Eine Datenbank",
      prompt: "Ich brauche eine kleine Datenbank.",
    },
    web: {
      label: "Website veröffentlichen",
      prompt: "Ich möchte eine Webanwendung in Containern veröffentlichen.",
    },
  },
};
