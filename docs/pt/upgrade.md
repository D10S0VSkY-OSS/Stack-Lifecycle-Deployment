# Upgrade da 3.x

A versão 4 é uma plataforma nova com a mesma ideia. Leia isto antes de mexer em uma instalação em uso.

## Stack Lifecycle Deployment agora é Cloud Stack

O projeto se chamava Stack Lifecycle Deployment, ou SLD, até a versão 3. A partir da versão 4, ele se chama **Cloud Stack**. É o mesmo projeto, do mesmo autor.

O repositório mantém o endereço `Stack-Lifecycle-Deployment` para que os links e as referências que outros sites e projetos já têm continuem funcionando. As imagens e as configurações também mantêm os prefixos `sld-` e `SLD_`. O que mudou na versão 4 está na lista a seguir.

## O que saiu

| Na 3.x | Na 4.0 |
| --- | --- |
| MySQL | Somente PostgreSQL |
| `sld-dashboard` (Flask) | `sld-web` (Next.js) |
| `sld-schedule` | O serviço `schedule`, a partir da imagem da API |
| API `/api/v1` | Somente `/api/v2` |
| `sld_cli.py` | `deploy/compose/init.sh` e `sld-cli` |
| Manifests do Kustomize | Chart Helm |
| Squads | Projetos, dentro de um workspace |
| Imagens `latest` | Uma versão fixa, como `4.0.0`. `latest` continua na 3.x para que uma instalação antiga não passe sozinha para a 4.0. |
| Licença MIT | Apache License 2.0. As versões até a 3.6 continuam MIT. |

## O caminho seguro

Instale a 4.0 ao lado da antiga e passe as stacks para ela uma de cada vez:

1. Instale a 4.0 com um banco de dados próprio.
2. Adicione as contas e as stacks de novo.
3. Para cada deployment, mova o state do Terraform dele para a nova instalação e rode um plan. Ele deve dizer que não há nada a alterar.
4. Desligue a instalação antiga quando todos os plans estiverem limpos.

## Reaproveitando o banco de dados antigo

A API migra o schema ao iniciar: os squads viram projetos de um primeiro workspace, e as funções são mapeadas para as novas. Ela precisa de PostgreSQL, então, a partir do MySQL, copie os dados antes com o [pgloader](https://pgloader.io/) e rode o [`postgres-post-migrate.sql`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/blob/master/play-with-sld/migrations/postgres-post-migrate.sql) depois dele.

> Trabalhe em uma cópia e guarde o `SLD_SECRET_VAULT` antigo. Esse caminho já foi usado entre versões de desenvolvimento. Ele não foi testado a partir das versões 3.x.

A versão 4 se recusa a iniciar com as chaves de vault e de secret que os exemplos antigos publicavam. Se a sua é uma delas, siga o caminho seguro.
