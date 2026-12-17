/** English copy of a new install's administrator and its guided first steps. */
export const setup = {
  title: "Create your administrator",
  intro: "This install is new. This account will own everything; you can invite more people later.",
  username: "Username",
  usernameHelp: "3 to 12 letters, digits, hyphens or underscores. Starts with a letter.",
  password: "Password",
  passwordHelp: "At least 8 characters, with a capital, a number and a symbol.",
  confirm: "Repeat the password",
  code: "Setup code",
  codeHelp: "A command on the server gives it to you: see “First steps” in the docs.",
  submit: "Create and sign in",
  creating: "Creating…",
  errors: {
    mismatch: "The passwords do not match.",
    weak: "The password does not meet the requirements.",
    code: "The setup code is not right.",
    taken: "An administrator already exists. Sign in.",
    failed: "Could not create it. Check the username and try again.",
  },
};

export const firstSteps = {
  later: "Go to the dashboard",
  next: "Next",
  done: "done",
  model: "Connect my AI assistant",
  modelTitle: "Your AI assistant (optional)",
  reminder: "{count, plural, one {# step} other {# steps}} left to your first deployment.",
  continue: "Continue",
  hide: "Hide",
  steps: {
    project: {
      label: "{Term}",
      title: "Hi! I'm your Kiboop",
      text: "Five steps to your first deployment. Start with the name of what you will build.",
    },
    git: {
      label: "Git",
      title: "Where is your code?",
      text: "Optional. Needed for private repositories and to create new applications.",
    },
    cloud: {
      label: "Cloud",
      title: "Connect a cloud",
      text: "Your infrastructure will be created there. Keys are encrypted and never shown again.",
    },
    stack: {
      label: "Stack",
      title: "Choose what to deploy",
      text: "Start with a ready-made one or bring your own repository.",
    },
    deploy: {
      label: "Deploy",
      title: "Last step: deploy",
      text: "You will see the plan first. Nothing is created until you approve it.",
    },
  },
  git: {
    host: "Git provider",
    token: "Access token",
    connect: "Connect",
    skip: "My code is public, skip",
    connected: "Git is already connected.",
    help: {
      github: "On GitHub: Settings → Developer settings → Tokens. Scopes: repo and workflow.",
      gitlab: "On GitLab: Preferences → Access tokens. Scope: read_repository.",
    },
  },
  cloud: {
    skip: "Skip for now",
  },
  stack: {
    use: "Use this one",
    own: "My own repository",
    ownText: "Terraform, Helm and more, from any Git repository.",
    ownAction: "Bring my repository",
  },
  deploy: {
    noStack: "A stack is needed first.",
    pickStack: "Choose a stack",
    action: "Deploy",
  },
};
