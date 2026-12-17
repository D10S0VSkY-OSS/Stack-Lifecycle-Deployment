# Primeiros passos

De uma instalação vazia ao primeiro deployment, em cinco passos.

## 1. Crie o administrador

Abra o portal. Em uma instalação nova ele pede para criar o administrador, dono de tudo, e depois um guia leva você ao primeiro deployment em cinco passos. A página se fecha para sempre quando já existe um usuário.

Sem navegador, rode-o dentro do contêiner da API. Ele pede a senha e cria `admin`.

```sh
docker compose exec api python first_admin.py                              # Docker Compose
kubectl -n cloudstack exec -it deploy/cloudstack-api -- python first_admin.py   # Kubernetes
```

Se a instalação não estiver em `localhost`, a página também pede um código, para que ninguém chegue antes de você. Peça-o no servidor:

```sh
docker compose exec api python -m src.identity.infrastructure.setup_code
```

Sem acesso ao contêiner, calcule-o a partir do segredo da instalação:

```sh
printf first-administrator | openssl dgst -sha256 -hmac "$SLD_SECRET_KEY" -r | cut -c1-20
```

## 2. Dê um nome ao seu projeto

O guia pede isso: um projeto reúne seus deployments e tem ambientes, como `dev` e `prod`. Depois você pode conectar o Git, e é opcional: um repositório público não precisa de nada. As seções seguintes são os mesmos passos, sem o guia.

## 3. Conecte uma conta

Em **Fornecedores**, adicione uma conta AWS, Google Cloud, Azure, Kubernetes, SSH ou vSphere e vincule-a a um ambiente. Os secrets dela são criptografados antes de serem guardados, e a API nunca os devolve.

## 4. Adicione uma stack

Uma stack é uma pasta em um repositório Git. Em **Stacks**, informe o repositório, a branch, a pasta e o engine. O nome começa com o provedor: `aws_`, `gcp_`, `azure_`, `k8s_`, `vps_`, `vsphere_` ou `custom_`.

Uma pasta de Terraform precisa de um `variables.tf`: o formulário do deployment é gerado a partir dele.

## 5. Faça o deploy

Em **Deployments**, escolha a stack, o projeto e o ambiente, preencha o formulário e rode um plan. Revise-o e depois faça o apply. O log é ao vivo, e **Destroy** remove o que foi criado.

Há stacks de exemplo para todos os engines em [`examples/`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/examples/localstack).
