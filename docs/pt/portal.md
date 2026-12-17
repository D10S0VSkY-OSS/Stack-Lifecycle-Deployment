# Conhecendo o portal

Para que serve cada seção e quem pode usá-la.

| Seção | O que você faz nela |
| --- | --- |
| Deployments | Plan, apply, destroy e verificação de drift. Cada um guarda o seu log, o custo estimado e o histórico. |
| Stacks | Registre as pastas Git que podem ser implantadas e escolha quais projetos podem usá-las. |
| [Blueprints](blueprints.md) | Escolha uma peça pronta, preencha o formulário e implante-a. |
| [Workflows](workflows.md) | Implante várias stacks em ordem, com aprovações. |
| Agendamentos | Execute um deployment, uma verificação de drift, uma política ou um scan conforme um cronograma. |
| Fornecedores | Conecte contas de cloud, clusters e servidores. |
| [Kubernetes](clusters.md) | Veja e gerencie o que roda no Kubernetes. |
| Integrações | Guarde os tokens do GitHub, GitLab, Jira e outros. Os repositórios privados os usam. |
| Scans (Pro) | Verifique o código das suas stacks e a postura das suas contas de cloud, uma vez ou todos os dias. Um achado com correção conhecida leva à sua regra. |
| Governança (Pro) | Vigie uma conta com regras prontas, de segurança ou de custo. Elas só avisam até você escolher corrigir, e para apagar é preciso digitar o nome da conta. Corrigir exige uma função que permita isso. |
| FinOps | Compare orçamentos com gastos e revise economias. |

## Funções

Uma função vale onde você a atribui: um workspace, um projeto ou um ambiente.

| Função | Pode |
| --- | --- |
| Proprietário | Tudo no workspace |
| Administrador | Gerenciar stacks, deployments, membros e integrações |
| Desenvolvimento | Implantar e ler |
| Conta de serviço | Implantar e ler, para scripts e API keys |
| FinOps | Gerenciar orçamentos e custos, e ler |
| Auditor | Somente leitura |
| Leitor | Somente leitura, onde for atribuída |

Você pode criar as suas próprias funções em **Funções**.

## Exportar para CSV

O [cliente de terminal](api.md#cliente-de-terminal) grava deployments, stacks, tasks, atividade ou usuários em um arquivo, apenas com as linhas que você pode ver:

```sh
SLD_TOKEN=... ./sld-cli export deployments deployments.csv
```
