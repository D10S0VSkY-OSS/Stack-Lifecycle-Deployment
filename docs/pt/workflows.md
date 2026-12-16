# Workflows

Um workflow implanta várias stacks em ordem, com aprovações e condições entre elas.

## Monte um

Em **Workflows**, crie um e adicione passos. Um passo roda quando os passos de que ele precisa terminaram, e passos que não dependem uns dos outros rodam ao mesmo tempo.

| Passo | O que faz |
| --- | --- |
| Stack | Implanta uma stack em um projeto e ambiente |
| Aprovação | Espera por uma pessoa |
| Condição | Compara um output de um passo anterior e abre um ramo |
| Join | Espera por vários ramos |
| Delay | Espera, por até sete dias |
| Rollback | Destrói o que um passo anterior implantou |
| Trigger | Marca onde a execução começa |
| Notify | Envia uma mensagem às suas integrações |

## Passe valores entre passos

Uma variável pode receber um output de um passo anterior com `${step.outputs.name}`, por exemplo o endereço de um servidor que o Terraform criou para o passo de Ansible que o configura. Veja [Ansible via SSH](ansible.md).

## Quando algo falha

- Os passos que dependiam dele não rodam, e a execução é marcada como falha.
- Um passo pode ser marcado para rodar apenas em caso de falha, como um rollback ou uma mensagem.
- Um passo que falhou pode ser repetido sem começar do zero.

## Mantenha a execução andando

Uma execução passa sozinha para o próximo passo, em cerca de 15 segundos, ou de imediato se a página dela está aberta. Continua com as permissões de quem a iniciou: se essa pessoa as perder, ela para ali. Após 7 dias só avança quando alguém a abre.

Ao atualizar a partir da 4.0.0, as execuções que esperavam porque ninguém tinha a página aberta voltam a avançar. Cancele antes as que você não quer mais.

## Pela API

| Chamada | Sob `/api/v2/workspaces/{ws}` |
| --- | --- |
| Criar ou listar | `POST`, `GET /workflows` |
| Iniciar uma execução | `POST /workflows/{id}/runs` |
| Ler uma execução e seus passos | `GET /workflow-runs/{id}` |
| Levar a execução ao próximo passo agora | `POST /workflow-runs/{id}/advances` |
| Aprovar ou rejeitar um passo | `POST /workflow-runs/{id}/nodes/{key}/approvals`, `/rejections` |
| Repetir um passo | `POST /workflow-runs/{id}/nodes/{key}/retries` |
| Cancelar | `POST /workflow-runs/{id}/cancellation` |
