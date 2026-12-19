/** "Crear con Kiboop": plain words only, people here may not be technical. */
export const create = {
  title: "Criar com o Kiboop",
  subtitle: "Diga por palavras suas o que precisa. O Kiboop prepara e você decide se é criado.",
  how: "Como funciona",
  promise: "Nada é criado, alterado ou apagado sem que uma pessoa carregue no botão.",
  progress: "Progresso",
  official: "oficial",
  seeChange: "Ver a alteração guardada",
  openResult: "Ver o que foi criado",
  following: "A preparar: {what}. Siga os passos ao lado.",
  steps: {
    understand: {
      now: "Perceber o que precisa",
      done: "Percebido",
    },
    pieces: {
      now: "Escolher as peças",
      done: "Peças escolhidas",
    },
    design: {
      now: "Rever o desenho",
      done: "Desenho revisto",
    },
    save: {
      now: "Guardar no repositório",
      done: "Guardado no repositório",
    },
    plan: {
      now: "Calcular as alterações",
      done: "Alterações calculadas",
    },
    approve: {
      now: "A sua decisão",
      done: "Aprovado",
    },
    create: {
      now: "Criar",
      done: "Criado e a funcionar",
    },
  },
  states: {
    done: "feito",
    running: "em curso",
    waiting: "à sua espera",
    failed: "falhou",
    todo: "por fazer",
  },
  review: {
    accountProject: "Vazio: o da conta ligada",
    notOfficial: "Usa peças de um repositório próprio, não oficiais. Veja-as antes de continuar.",
    go: "Continuar",
    safe: "Isto só guarda e calcula o que mudaria. Ainda não cria nada.",
  },
  changes: {
    none: "Nada a alterar",
    add: "{count, plural, one {Será criada # coisa} other {Serão criadas # coisas}}",
    change: "{count, plural, one {mudará #} other {mudarão #}}",
    destroy: "{count, plural, one {será apagada #} other {serão apagadas #}}",
    cost: "cerca de {amount} por mês",
    usage: "o custo depende do uso",
    noCost: "sem estimativa de custo",
  },
  approve: {
    someoneElse:
      "Falta a aprovação de alguém com permissão. Depois disso, continua a partir daqui.",
    where:
      "«{name}» será criado em {project}, ambiente {environment}. Ficará registado em seu nome.",
    create: "Criar agora",
    open: "Ver a implementação",
  },
  failed: {
    run: "Este passo não terminou bem. Não se perdeu nada.",
    retry: "Tentar de novo",
    ask: "Pedir ao Kiboop",
    askPrompt:
      "A implementação «{name}» falhou (tarefa {task}). Diz-me a causa numa linha e propõe a correção.",
    askSavePrompt:
      "Não foi possível guardar a proposta: «{reason}». Explica-me o que se passa e como resolvo.",
  },
  details: {
    title: "Ver detalhes técnicos",
  },
  repo: {
    missing: "Primeiro, escolha o repositório onde se guardam os stacks novos.",
    label: "Repositório para os stacks novos",
    save: "Guardar",
    hint: "Tem de existir e ter pelo menos um commit. Precisa de uma integração com permissão de escrita:",
    integrations: "ver integrações",
    askAdmin: "Peça a quem gere o workspace que escolha o repositório dos stacks novos.",
    savedIn: "Guarda-se em {repo}.",
    change: "Alterar",
  },
  ideas: {
    files: {
      label: "Guardar ficheiros",
      prompt: "Preciso de um sítio seguro para guardar ficheiros.",
    },
    network: {
      label: "Uma rede privada",
      prompt: "Preciso de uma rede privada para a minha equipa.",
    },
    database: {
      label: "Uma base de dados",
      prompt: "Preciso de uma base de dados pequena.",
    },
    web: {
      label: "Publicar um site",
      prompt: "Quero publicar uma aplicação web em contentores.",
    },
  },
};
