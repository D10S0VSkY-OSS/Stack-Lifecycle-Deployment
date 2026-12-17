import type { Messages } from "../types";

/** What a workspace calls its projects: presets and the Definições › Terminologia screen. */
export const projectTerm: Messages["projectTerm"] = {
  /** Column headers and field labels. */
  label: "{Term}",
  labelPlural: "{Terms}",
  total: "{Terms}",
  pickOrAll: "— todos, ou um por {term} —",
  byTerm: "Deployments por {term}",
  budgetVsSpend: "Gasto vs orçamento por {term}",
  newBudget: "Novo orçamento por {term}",
  picker: {
    all: "{gender, select, f {Todas as} other {Todos os}} {terms}",
    choose: "Escolha {terms}",
    remove: "Remover {name}",
    none: "Nenhum resultado",
  },
  presets: {
    project: { singular: "projeto", plural: "projetos", gender: "m", example: "Pagamentos, Web pública" },
    application: { singular: "aplicação", plural: "aplicações", gender: "f", example: "Checkout, App móvel" },
    squad: { singular: "squad", plural: "squads", gender: "f", example: "Squad Pagamentos, Squad Core" },
    team: { singular: "equipa", plural: "equipas", gender: "f", example: "Plataforma, Dados" },
    account: { singular: "conta", plural: "contas", gender: "f", example: "Cliente Acme, Cliente Beta" },
    service: { singular: "serviço", plural: "serviços", gender: "m", example: "API de encomendas, Faturação" },
    product: { singular: "produto", plural: "produtos", gender: "m", example: "Cloud, On-prem" },
  },
  settings: {
    title: "Terminologia",
    intro:
      "Escolher como se chama neste workspace o que agrupa stacks, deployments e permissões. É apenas uma etiqueta: a API continua a chamar-lhe «projects».",
    legend: "Nome da entidade",
    custom: "Personalizado",
    customExample: "Escrever palavras próprias",
    singular: "Singular",
    plural: "Plural",
    gender: "Género",
    masculine: "Masculino (o, novo)",
    feminine: "Feminino (a, nova)",
    labelHint: "Até 24 letras; espaços entre palavras. Em minúsculas, salvo se for um nome próprio.",
    invalid: "Rever o singular e o plural: apenas letras e espaços, até 24.",
    preview: "Assim vai ficar",
    previewNew: "{gender, select, f {Nova} other {Novo}} {term}",
    previewAll: "{gender, select, f {Todas as} other {Todos os}} {terms}",
    previewThe: "Eliminar {gender, select, f {a} other {o}} {term} «Pagamentos»",
    save: "Guardar terminologia",
    saved: "Guardado.",
    failed: "Não foi possível guardar. Só os proprietários e administradores a podem alterar.",
    readOnly: "Só os proprietários e administradores podem alterar a terminologia.",
  },
  onboarding: {
    legend: "Como se chama ao que cada equipa implementa?",
    hint: "Pode ser alterado depois em Definições › Terminologia.",
  },
};
