import type { Messages } from "../types";

/** pt-PT copy of the blueprints gallery. `creates` holds one item per line. */
export const blueprints: Messages["blueprints"] = {
  title: "Blueprints",
  description: "Comece com peças prontas a implementar, da plataforma e da sua equipa.",
  search: "Pesquisar blueprints",
  filters: "Filtros",
  clearFilters: "Limpar filtros",
  emptyTitle: "Nenhum blueprint corresponde",
  emptyText: "Tente outro texto ou limpe os filtros.",
  notFound: "Este blueprint não existe ou não o pode ver.",
  viewCode: "Ver código",
  viewStack: "Ver stack",
  adding: "A adicionar…",
  addFailed: "Não foi possível adicionar. Verifique se a plataforma chega a github.com.",
  creates: "O que cria",
  bills: "É criado na sua conta e cobrado pelo seu fornecedor. Verá o plano antes de aplicar.",
  facets: { source: "Origem", provider: "Fornecedor", engine: "Motor" },
  sources: { app: "Nova aplicação", team: "Da sua equipa", starter: "Da plataforma", workflow: "Workflow" },
  appCreates: "Um repositório privado no seu GitHub, com o código, a infraestrutura e a implementação automática\nUm serviço do Cloud Run que desce a zero sem tráfego\nUm registo para as suas imagens\nO acesso desse repositório à Google, sem chaves guardadas",
  newApp: {
    notConnected: "Não há nenhum GitHub ligado aqui. Adicione-o em Integrações.",
    title: "Criar uma aplicação",
    create: "Criar aplicação",
    creating: "A criar o repositório…",
    name: "Nome",
    nameHelp: "Será o nome do repositório. Minúsculas, números e hífenes; começa por uma letra.",
    owner: "Organização do GitHub",
    ownerHelp: "Vazio: a conta do token.",
    project: "{Term}",
    everyProject: "{gender, select, f {Todas as} other {Todos os}} {terms}",
    token: "Usa o token do GitHub das suas integrações. Precisa de permissão para criar repositórios e workflows.",
    integrations: "Ver integrações",
  },
  apps: {
    nextjs: { name: "Site com Next.js", text: "Um site em React, pronto para crescer." },
    fastapi: { name: "API em Python", text: "Uma API com FastAPI e a sua documentação." },
    node_api: { name: "API em Node", text: "Uma API pequena, sem dependências." },
    static_site: { name: "Páginas estáticas", text: "HTML servido pelo nginx." },
  },
  starters: {
    aws_static_site: {
      name: "Site estático",
      text: "Páginas num bucket privado, servidas por HTTPS com o CloudFront.",
      creates: "Um bucket S3 privado e cifrado, com uma primeira página\nUma distribuição do CloudFront com HTTPS\nA permissão para que só essa distribuição leia o bucket",
    },
    gcp_web_service: {
      name: "Serviço web",
      text: "O seu contentor no Cloud Run, que desce a zero sem tráfego.",
      creates: "Um serviço do Cloud Run com a imagem que escolher\nEscala de zero até ao máximo que indicar\nAcesso público só se o ativar",
    },
    k8s_web_app: {
      name: "Aplicação web",
      text: "Um contentor com várias cópias atrás de um Service.",
      creates: "Um Deployment com várias cópias, sem permissões de administrador\nUm Service dentro do cluster, na porta 80",
    },
    aws_private_bucket: {
      name: "Bucket privado",
      text: "Um bucket S3 cifrado, com versões e sem acesso público.",
      creates: "Um bucket S3 com cifra e versões\nO bloqueio de todo o acesso público",
    },
    azure_storage: {
      name: "Armazenamento",
      text: "Uma conta de armazenamento fechada, com um contentor privado.",
      creates: "Um grupo de recursos\nUma conta de armazenamento com versões, aberta só aos endereços que indicar\nUm contentor privado",
    },
  },
};
