# Docker Compose

Uma máquina com Docker e Compose 2.24 ou posterior. Reserve 4 GB de memória para a light e 8 GB para a Pro.

## Instalação

```sh
git clone https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment.git
cd Stack-Lifecycle-Deployment/deploy/compose
./init.sh light        # ou: ./init.sh pro
docker compose up -d
docker compose exec api python first_admin.py
```

Abra <http://localhost:3110> e continue com os [primeiros passos](first-steps.md).

O `init.sh` grava o `.env` com um novo valor aleatório para cada secret. Ele nunca sobrescreve um existente.

> Faça backup do `.env`. Sem o `SLD_SECRET_VAULT` dele, as credenciais de cloud no banco de dados não podem mais ser lidas.

Para construir as imagens a partir do código-fonte em vez de baixá-las, rode `docker compose up -d --build`.

## Coloque-o em um domínio

O portal escuta em `127.0.0.1:3110`, e nenhum outro serviço é publicado. Coloque na frente dele um reverse proxy com TLS e informe à plataforma o endereço dela:

```sh
# .env
SLD_PUBLIC_URL=https://cloudstack.example.com
```

Com o Caddy, a configuração inteira é esta:

```text
cloudstack.example.com {
    reverse_proxy 127.0.0.1:3110
}
```

Rode `docker compose up -d` de novo. Com um endereço `https`, o cookie de sessão só é enviado por TLS.

## Configurações

| Variável | Padrão | O que é |
| --- | --- | --- |
| `SLD_PUBLIC_URL` | `http://localhost:3110` | O endereço que as pessoas abrem |
| `SLD_WEB_BIND` | `127.0.0.1:3110` | Onde o portal escuta |
| `SLD_VERSION` | `4.0.0` | Versão das imagens |
| `SLD_REGISTRY` | `d10s0vsky` | O seu próprio registry, se você espelha as imagens |

Para qualquer outra coisa, como single sign-on ou clusters privados, adicione um `compose.override.yaml` e coloque-o por último em `COMPOSE_FILE`. Veja [configuração](configuration.md).

## Backup e upgrade

```sh
docker compose exec postgres pg_dump -U cloudstack cloudstack > cloudstack.sql
docker compose cp remote-state:/data ./states
```

Para fazer o upgrade, faça backup, altere `SLD_VERSION` e rode `docker compose up -d`. A API migra o banco de dados ao iniciar.
