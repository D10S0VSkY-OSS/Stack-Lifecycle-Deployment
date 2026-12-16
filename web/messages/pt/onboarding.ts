import type { Messages } from "../types";

/** Sign-in and first steps of a new workspace. */
export const auth: Messages["auth"] = {
  title: "Stack Lifecycle Deployment",
  subtitle: "Iniciar sessão com a sua conta da plataforma",
  username: "Utilizador",
  password: "Palavra-passe",
  submit: "Entrar",
  or: "ou com o seu utilizador",
  continueWith: "Continuar com {provider}",
  providers: { google: "Google", entra: "Microsoft" },
  errors: {
    invalid: "Utilizador ou palavra-passe incorretos",
    throttled: "Demasiadas tentativas. Aguardar um momento e tentar novamente.",
    sso: "Não foi possível iniciar sessão com esse fornecedor. Tentar novamente.",
  },
};

export const onboarding: Messages["onboarding"] = {
  steps: "Passo {current} de {total}",
  skip: "Ignorar por agora",
  workspace: {
    title: "Criar o seu workspace",
    intro:
      "Um workspace agrupa os seus {terms}, contas cloud e equipa. Mais pessoas podem ser convidadas depois.",
    name: "Nome",
    namePlaceholder: "Acme Platform",
    slug: "Identificador",
    slugHint: "Aparece nas ligações: /w/{slug}. Minúsculas, números e hífenes.",
    create: "Criar workspace",
    taken: "Esse identificador já está em uso. Tentar outro.",
    failed: "Não foi possível criar o workspace.",
  },
  cloud: {
    title: "Ligar as suas contas cloud",
    intro:
      "Ligar um fornecedor para implementar nele. Pode ser feito agora ou mais tarde, em Fornecedores.",
    connect: "Ligar",
    connectTo: "Ligar {name}",
    connected: "{count, plural, one {# conta ligada} other {# contas ligadas}}",
    start: "Ir para o painel",
    cards: {
      aws: { name: "AWS", subtitle: "Amazon Web Services" },
      azure: { name: "Azure", subtitle: "Microsoft Azure" },
      gcp: { name: "Google Cloud", subtitle: "Google Cloud Platform" },
      custom: { name: "Personalizado", subtitle: "Variáveis próprias para a ferramenta IaC" },
      ssh: { name: "VPS (SSH)", subtitle: "Um servidor por SSH, com a chave de host fixada" },
      kubernetes: { name: "Kubernetes", subtitle: "Um cluster através do seu kubeconfig" },
    },
  },
  projects: {
    deleteNamed: "Apagar {name}",
    deleteBody: "Só pode ser apagado quando nada o usa (implementações, análises, contas cloud ou outros recursos).",
    inUse: "Não pode ser apagado: ainda há algo que o usa (implementações, análises, contas cloud ou outros recursos).",
    deleteFailed: "Não foi possível apagar.",
    intro: "{gender, select, f {As} other {Os}} {terms} separam equipas ou produtos. Os ambientes partilhados servem {gender, select, f {todas as} other {todos os}} {terms}; também pode criar um só para {gender, select, f {uma} other {um}} {term}.",
    list: "{Terms} e ambientes",
    shared: "Partilhados por {gender, select, f {todas as} other {todos os}} {terms}",
    none: "Ainda não há ambientes partilhados.",
    empty: "Ainda não há {terms}.",
    newProject: "{gender, select, f {Nova} other {Novo}} {term}",
    newEnvironment: "Novo ambiente",
    envName: "Nome do ambiente",
    envScope: "Para",
    addEnvironment: "Adicionar ambiente",
    envTaken: "Esse ambiente já existe aí.",
    envFailed: "Não foi possível criar o ambiente.",
  },
  project: {
    title: "{gender, select, f {Criar a sua primeira} other {Criar o seu primeiro}} {term}",
    intro: "{gender, select, f {As} other {Os}} {terms} separam equipas ou produtos. Os ambientes são partilhados entre {terms}.",
    name: "Nome {gender, select, f {da} other {do}} {term}",
    namePlaceholder: "Pagamentos",
    environments: "Ambientes",
    addEnvironment: "Adicionar ambiente",
    removeEnvironment: "Remover {name}",
    existing: "Já tem: {names}",
    create: "Criar {term}",
    failed: "Não foi possível criar {gender, select, f {a} other {o}} {term}.",
    finish: "Ir para o painel",
  },
};
