/** "Crear con Kiboop": plain words only, people here may not be technical. */
export const create = {
  title: "Create with Kiboop",
  subtitle:
    "Say what you need in your own words. Kiboop prepares it and you decide whether it gets created.",
  how: "How it works",
  promise: "Nothing is created, changed or deleted until a person presses the button.",
  progress: "Progress",
  official: "official",
  seeChange: "See the saved change",
  openResult: "See what was created",
  following: "Preparing: {what}. Follow the steps alongside.",
  steps: {
    understand: {
      now: "Understand what you need",
      done: "Understood",
    },
    pieces: {
      now: "Choose the pieces",
      done: "Pieces chosen",
    },
    design: {
      now: "Review the design",
      done: "Design reviewed",
    },
    save: {
      now: "Save it in the repository",
      done: "Saved in the repository",
    },
    plan: {
      now: "Work out the changes",
      done: "Changes worked out",
    },
    approve: {
      now: "Your decision",
      done: "Approved",
    },
    create: {
      now: "Create it",
      done: "Created and running",
    },
  },
  states: {
    done: "done",
    running: "in progress",
    waiting: "waiting for you",
    failed: "failed",
    todo: "to do",
  },
  review: {
    accountProject: "Empty: the connected account's",
    notOfficial:
      "It uses pieces from your own repository, not official ones. Have a look before going on.",
    go: "Continue",
    safe: "This only saves it and works out what would change. It creates nothing yet.",
  },
  changes: {
    none: "Nothing to change",
    add: "{count, plural, one {# thing will be created} other {# things will be created}}",
    change: "{count, plural, one {# will change} other {# will change}}",
    destroy: "{count, plural, one {# will be deleted} other {# will be deleted}}",
    cost: "about {amount} a month",
    usage: "the cost depends on use",
    noCost: "no cost estimate",
  },
  approve: {
    someoneElse:
      "Someone with permission has to approve it. Once they do, it carries on from here.",
    where:
      "“{name}” will be created in {project}, environment {environment}. It will be recorded under your name.",
    create: "Create now",
    open: "See the deployment",
  },
  failed: {
    run: "This step did not finish well. Nothing is lost.",
    retry: "Try again",
    ask: "Let Kiboop look at it",
    askPrompt:
      "The deployment “{name}” failed (task {task}). Tell me the cause in one line and propose the fix.",
    askSavePrompt:
      "The proposal could not be saved: “{reason}”. Explain what is wrong and how I fix it.",
  },
  details: {
    title: "See technical details",
  },
  repo: {
    missing: "First, choose the repository where new stacks are saved.",
    label: "Repository for new stacks",
    save: "Save",
    hint: "It must exist and have at least one commit. It needs an integration that can write:",
    integrations: "see integrations",
    askAdmin:
      "Ask whoever manages the workspace to choose the repository where new stacks are saved.",
    savedIn: "Saved in {repo}.",
    change: "Change",
  },
  ideas: {
    files: {
      label: "Store files",
      prompt: "I need a safe place to store files.",
    },
    network: {
      label: "A private network",
      prompt: "I need a private network for my team.",
    },
    database: {
      label: "A database",
      prompt: "I need a small database.",
    },
    web: {
      label: "Publish a website",
      prompt: "I want to publish a web application in containers.",
    },
  },
};
