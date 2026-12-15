# Primeiros passos

De uma instalação vazia ao primeiro deployment, em cinco passos.

## 1. Crie o administrador

Rode-o dentro do contêiner da API. Ele pede a senha, e a plataforma o recusa quando já existe um administrador.

```sh
docker compose exec api python first_admin.py                              # Docker Compose
kubectl -n cloudstack exec -it deploy/cloudstack-api -- python first_admin.py   # Kubernetes
```

Entre como `admin`.

## 2. Crie um workspace

O portal pede isso na primeira vez. Um workspace contém projetos, e cada projeto tem ambientes, como `dev` e `prod`.

## 3. Conecte uma conta

Em **Fornecedores**, adicione uma conta AWS, Google Cloud, Azure, Kubernetes, SSH ou vSphere e vincule-a a um ambiente. Os secrets dela são criptografados antes de serem guardados, e a API nunca os devolve.

## 4. Adicione uma stack

Uma stack é uma pasta em um repositório Git. Em **Stacks**, informe o repositório, a branch, a pasta e o engine. O nome começa com o provedor: `aws_`, `gcp_`, `azure_`, `k8s_`, `vps_`, `vsphere_` ou `custom_`.

Uma pasta de Terraform precisa de um `variables.tf`: o formulário do deployment é gerado a partir dele.

## 5. Faça o deploy

Em **Deployments**, escolha a stack, o projeto e o ambiente, preencha o formulário e rode um plan. Revise-o e depois faça o apply. O log é ao vivo, e **Destroy** remove o que foi criado.

Há stacks de exemplo para todos os engines em [`examples/`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/examples/localstack).
