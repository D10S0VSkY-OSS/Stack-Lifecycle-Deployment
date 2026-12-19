# Clusters Kubernetes

A página **Kubernetes** mostra o que roda nos clusters de um workspace e faz algumas
mudanças: escalar, reinício gradual (rolling restart), apagar um pod e server-side apply. Os logs dos pods abrem no
painel de logs à direita, como os logs dos deployments. A API chama o cluster diretamente
(`src/clusters`).

## Adicionando um cluster

Um cluster é uma **conta Kubernetes em Fornecedores** (Fornecedores → Kubernetes): a mesma
conta navega pelo cluster aqui e roda os engines helm e kustomize. Adicionar,
alterar e remover acontece lá, com `cloud-accounts:write`. São três
valores, nunca um kubeconfig, porque os plugins exec e auth-provider do kubeconfig rodam
comandos:

| Campo | O que é |
|-------|------------|
| Servidor da API | `https://host[:port]`, sem caminho |
| Certificado da CA | PEM, de 1 a 5 certificados. O servidor precisa encadear até ela; as CAs do sistema não são usadas. |
| Token | Bearer token de uma service account. É guardado selado (`SLD_SECRET_VAULT`) e nunca devolvido. Mudar o servidor ou a CA exige o token de novo. |

O RBAC do token decide o que o kiboUp Cloudstack AI pode fazer. Uma função somente leitura (`view` mais
`list` em secrets para os releases do Helm) basta para as abas de leitura.
Escalar, reiniciar, apagar pod e apply exigem verbos de escrita nesses objetos.

```sh
kubectl -n kube-system create serviceaccount sld
kubectl create clusterrolebinding sld-view --clusterrole=view --serviceaccount=kube-system:sld
kubectl -n kube-system apply -f - <<'EOF'
apiVersion: v1
kind: Secret
metadata: {name: sld-token, annotations: {kubernetes.io/service-account.name: sld}}
type: kubernetes.io/service-account-token
EOF
kubectl -n kube-system get secret sld-token -o jsonpath='{.data.token}' | base64 -d
```

## Regras de rede (SSRF)

- O servidor deve resolver apenas para endereços públicos.
- Um servidor privado (kind, um load balancer interno) deve ser listado por quem opera a plataforma
  em `SLD_KUBE_API_ALLOWLIST` (`host` ou `host:port`, separados por vírgula).
- A chamada vai para o endereço que foi verificado, com TLS validado contra a CA
  e o nome do host do cluster. Nenhum redirecionamento e nenhum proxy são seguidos.
- As respostas são limitadas a 16 MiB, e o timeout é de 5 s para conectar e 20 s para ler.

## Permissões

| Permissão | Permite | Concedida por |
|------------|--------|------------|
| `clusters:read` | Todas as abas; os logs dos pods também exigem `cloud-accounts:use` | toda função que lê |
| `clusters:operate` | Escalar, reiniciar, apagar pod | `deploy` |
| `clusters:apply` | Aplicar qualquer manifesto e rodar comandos nos pods (console), com os direitos do token | nenhuma função do sistema: proprietários e funções personalizadas |

Os logs dos pods, escalar, reiniciar, apagar pod e apply agem com o token da conta, então
também exigem `cloud-accounts:use` (concedida por `deploy`).

Os clusters aqui valem para o workspace inteiro: os vínculos da conta com projeto e ambiente
escolhem quais deployments a usam, não quem pode navegar por ela. Toda mudança
é gravada no log de atividade.

## O que ele mostra

- **Objetos de qualquer tipo do catálogo.** O catálogo está em
  `src/clusters/domain/kinds.py` e `addon_kinds.py`. Um tipo cujo CRD o cluster
  não tem aparece como "não instalado".
- **Secrets e config maps:** apenas os nomes das chaves; os valores nunca saem da API.
- **Releases do Helm:** lidos dos secrets de release do Helm. Deles saem apenas o nome do chart, a versão
  e a versão do app, nunca os values. Um release que o kiboUp Cloudstack AI implantou carrega
  o label `sld-deployment` e leva ao seu deployment; os demais aparecem como "Fora do
  kiboUp Cloudstack AI". Os charts são implantados a partir de uma stack, nunca por esta página.
- **Uso:** lido de `metrics.k8s.io`, quando há um metrics server rodando.
- **Add-ons:** detectados pelo grupo de API que servem ou pela carga de trabalho que rodam
  (`src/clusters/domain/catalog.py`): autoscaling de nós, DNS, certificados, sincronização
  de secrets, ingress, Gateway API, políticas de admissão, vulnerabilidades de imagens, custos,
  métricas e regras de alerta. A UI nomeia a capacidade, não o produto.

## Implantando charts e kustomizations

A visão do cluster acima serve para olhar e para correções rápidas. Para manter um chart ou uma
kustomization implantados, com plans, histórico e destroy, ela vira uma stack:

1. Em **Fornecedores → Kubernetes**, adicione uma conta com o mesmo servidor, CA e
   token, e vincule-a ao projeto e ao ambiente.
2. Crie uma stack com o nome `k8s_…` e engine `helm` (uma pasta com `Chart.yaml`) ou
   `kustomize` (uma pasta com `kustomization.yaml`). Importar um repositório
   detecta ambos e sugere o nome. Uma stack helm também pode pegar o chart de um
   repositório de charts: opções do engine `repository` (https), `chart` (o nome
   do chart) e `version`. Isso exige o container runner, cujo proxy de saída (egress) verifica
   cada conexão que o helm faz.
3. Implante como qualquer outra stack. As variáveis do Helm viram values; o Kustomize não aceita
   nenhuma. Ambos fazem destroy; nenhum detecta drift.

O worker escreve o próprio kubeconfig a partir da conta (endereço e CA fixados, sem
plugins exec). Para um cluster privado, ele precisa do mesmo `SLD_KUBE_API_ALLOWLIST` da API.
Opções do engine e limites: `sld-worker/CONTRACT.md`. Exemplos:
`examples/localstack/k8s-helm-hello` e `k8s-kustomize-hello`.

## Laboratório local (kind)

```sh
kind create cluster --name lab
docker network connect kind cloudstack-api-1   # de novo depois de recriar a API
```

Defina `SLD_KUBE_API_ALLOWLIST=lab-control-plane:6443` na API e no worker.

## Console do pod

**Consola**, em um pod, abre o painel à direita e roda um comando por vez em um
contêiner: seu stdout, stderr e código de saída voltam. Não há terminal nem
stdin, e não há shell a menos que você escreva um (`sh -c '…'`); um comando para após 20 s
e a saída é limitada a 256 KiB. Exige `clusters:apply` e `cloud-accounts:use`,
e cada comando é gravado no log de atividade.
