/** Portuguese copy of a new install's administrator and its guided first steps. */
export const setup = {
  title: "Crie seu administrador",
  intro: "Esta instalação é nova. Esta conta será dona de tudo; depois você poderá convidar mais pessoas.",
  username: "Usuário",
  usernameHelp: "De 3 a 12 letras, números, hífen ou sublinhado. Começa com uma letra.",
  password: "Senha",
  passwordHelp: "Pelo menos 8 caracteres, com uma maiúscula, um número e um símbolo.",
  confirm: "Repita a senha",
  code: "Código de instalação",
  codeHelp: "Um comando no servidor mostra o código: veja “Primeiros passos” na documentação.",
  submit: "Criar e entrar",
  creating: "Criando…",
  errors: {
    mismatch: "As senhas não coincidem.",
    weak: "A senha não atende aos requisitos.",
    code: "O código de instalação não está correto.",
    taken: "Já existe um administrador. Inicie sessão.",
    failed: "Não foi possível criar. Confira o usuário e tente de novo.",
  },
};

export const firstSteps = {
  later: "Ir para o painel",
  next: "Próximo",
  done: "feito",
  model: "Conectar meu assistente de IA",
  modelTitle: "Seu assistente de IA (opcional)",
  reminder: "{count, plural, one {Falta # passo} other {Faltam # passos}} para o seu primeiro deployment.",
  continue: "Continuar",
  hide: "Ocultar",
  steps: {
    project: {
      label: "{Term}",
      title: "Olá! Sou o seu Kiboop",
      text: "Cinco passos até o primeiro deployment. Comece pelo nome do que você vai construir.",
    },
    git: {
      label: "Git",
      title: "Onde está o seu código?",
      text: "Opcional. Necessário para repositórios privados e para criar novas aplicações.",
    },
    cloud: {
      label: "Nuvem",
      title: "Conecte uma nuvem",
      text: "Sua infraestrutura será criada ali. As chaves são criptografadas e nunca mais exibidas.",
    },
    stack: {
      label: "Stack",
      title: "Escolha o que implantar",
      text: "Comece com um pronto para usar ou traga seu próprio repositório.",
    },
    deploy: {
      label: "Implantar",
      title: "Último passo: implante",
      text: "Primeiro você verá o plano. Nada é criado sem a sua aprovação.",
    },
  },
  git: {
    host: "Provedor de Git",
    token: "Token de acesso",
    connect: "Conectar",
    skip: "Meu código é público, pular",
    connected: "O Git já está conectado.",
    help: {
      github: "No GitHub: Settings → Developer settings → Tokens. Permissões: repo e workflow.",
      gitlab: "No GitLab: Preferences → Access tokens. Permissão: read_repository.",
    },
  },
  cloud: {
    skip: "Pular por enquanto",
  },
  stack: {
    use: "Usar este",
    own: "Meu próprio repositório",
    ownText: "Terraform, Helm e mais, de qualquer repositório Git.",
    ownAction: "Trazer meu repositório",
  },
  deploy: {
    noStack: "Primeiro é preciso um stack.",
    pickStack: "Escolher um stack",
    action: "Implantar",
  },
};
