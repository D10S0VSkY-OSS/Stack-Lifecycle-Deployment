# Segurança e backups

O que a plataforma protege, o que ela deixa por sua conta e as duas coisas que você nunca deve perder.

## Faça backup destes dois

1. **`SLD_SECRET_VAULT`.** Sem ele, as credenciais de cloud guardadas não podem ser lidas, nem mesmo a partir de um backup do banco de dados.
2. **Os states do Terraform.** Eles são o elo entre a plataforma e o que ela implantou. Use um bucket com versionamento ou copie o volume.

Depois faça backup do Postgres, como faria com qualquer banco de dados.

## Quem pode ler as credenciais de cloud

Os jobs rodam dentro do worker, que guarda a chave do vault. O Terraform executa o código da stack, então **quem pode implantar uma stack escrita por ele mesmo pode ler as credenciais que o worker consegue abrir**. Isso é adequado para uma equipe que confia nos seus membros, e inadequado para estranhos.

Para um isolamento mais forte, o worker pode rodar cada job em um contêiner próprio, sem a chave do vault e com uma rede filtrada (`SLD_JOB_RUNNER=container`). Isso exige acesso a um daemon do Docker. O [`play-with-sld/docker`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/play-with-sld/docker) tem o proxy de saída (egress) que acompanha esse modo. Com `SLD_SAAS_MODE=true`, a plataforma se recusa a rodar jobs dentro do worker.

## O que já está fechado

- Apenas o portal é publicado. A API, o banco de dados e a fila ficam na rede interna.
- O navegador nunca guarda um token da API: o portal o mantém em um cookie que scripts não conseguem ler.
- As credenciais são somente de escrita. A API as guarda criptografadas e nunca as devolve.
- Cada job recebe um token para o próprio state, que expira.
- As conexões a endereços privados são recusadas, a menos que você as [liste](configuration.md#acessar-servidores-privados).
- Os contêineres da plataforma rodam sem root.

## Row-level security

O Postgres também pode impor a separação entre workspaces. Crie uma segunda role que não seja dona das tabelas, use-a como usuário normal e informe o endereço do dono em `SLD_DB_OWNER_URL`. A API configura as políticas ao iniciar.

## Reporte uma vulnerabilidade

Use o [reporte privado](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/security/advisories/new) no GitHub, não uma issue pública.
