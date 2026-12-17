# Blueprints

Um blueprint é uma peça de infraestrutura pronta para implantar: alguém a prepara uma vez e o resto da equipe preenche um formulário.

## Implante um

1. Abra **Stacks → Blueprints** e pesquise, ou abra **Filtros**: origem, fornecedor e motor.
2. Escolha um cartão e pressione **Implementar**. O formulário dele se abre.
3. Escolha o projeto e o ambiente, preencha o formulário e execute um plano. Revise-o e aplique-o.

## O que você vê

| Origem | O que contém |
| --- | --- |
| Nova aplicação | Uma aplicação inicial: cria o repositório, a infraestrutura e a implantação automática |
| Da sua equipa | As stacks do workspace que você pode ver |
| Da plataforma | Blueprints que vêm com a plataforma. Ao escolher um, ele é adicionado às suas stacks, aberto a todos os projetos |
| Workflow | [Workflows](workflows.md) com os passos já conectados |

Os da plataforma precisam de permissão para adicionar stacks e para implantar.

## Blueprints que vêm com a plataforma

| Blueprint | O que cria |
| --- | --- |
| `aws_private_bucket` | Um bucket S3 privado, criptografado e com versões |
| `aws_static_site` | Um bucket S3 privado atrás do CloudFront, por HTTPS |
| `azure_storage` | Uma conta de armazenamento com um contêiner privado, fechada exceto para os endereços que você indicar |
| `gcp_web_service` | Um contêiner no Cloud Run, privado a menos que você diga o contrário |
| `k8s_web_app` | Um Deployment e um Service |

Eles criam recursos na sua conta, cobrados pelo seu fornecedor. O código está em [`blueprints/`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/blueprints): para mudar um, copie a pasta para um repositório seu e adicione-a como stack. A plataforma precisa alcançar github.com para lê-los.

## Criar uma aplicação

Há quatro para começar: um site com Next.js, uma API em Python, uma API em Node e páginas estáticas. Hoje elas vão para o GitHub e o Google Cloud Run.

1. Em **Integrações**, adicione um token do GitHub. Um clássico precisa dos escopos `repo` e `workflow`; um detalhado, de escrita em Administration, Contents e Workflows.
2. Escolha a aplicação, pressione **Criar aplicação** e dê um nome a ela. A plataforma cria um repositório privado com o código em `app/` e o Terraform em `infra/`, e adiciona `infra/` como o stack `gcp-<nome>`.
3. Implante esse stack. O serviço responde com uma página de exemplo.
4. Copie a saída `google_cloud` da implantação. No GitHub, crie com ela a **variável** do Actions `GOOGLE_CLOUD`. Não é um segredo.
5. Execute o workflow **Deploy**. A partir daí, cada push em `app/` implanta a aplicação.

O GitHub entra no Google com identidade própria, só a partir desse repositório e da sua branch principal: nenhuma chave é guardada. O serviço é privado até você ativar `public`.

- Quem cria precisa de permissão para adicionar stacks e para ver integrações.
- A conta do Google Cloud precisa poder ativar APIs e gerenciar Cloud Run, Artifact Registry, contas de serviço e pools de identidades.
- O token também vai para o worker em cada implantação que clona um repositório desse servidor. Use um só para a plataforma, limitado à organização onde ela cria.
- Se algo falhar no meio, o repositório não é apagado: a mensagem dá o endereço e a etapa que falhou.

## Publique os seus

Cada stack é um blueprint. Coloque cada uma em uma pasta de um repositório Git e use **Importar do Git** para registrar várias de uma vez. Para que seja fácil escolher e preencher:

- Escreva uma descrição e escolha um ícone e tags: a busca os lê.
- Na página da stack, organize o formulário: seções, nomes, ajuda, listas de valores e valores padrão.
- Escolha quais projetos podem usá-la.
