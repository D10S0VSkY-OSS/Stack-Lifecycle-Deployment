# Docker Compose

Une machine avec Docker et Compose 2.24 ou une version ultérieure. Prévoyez 4 Go de mémoire pour Light et 8 Go pour Pro.

## Installer

```sh
git clone https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment.git
cd Stack-Lifecycle-Deployment/deploy/compose
./init.sh light        # ou : ./init.sh pro
docker compose up -d
docker compose exec api python first_admin.py
```

Ouvrez <http://localhost:3110> et poursuivez avec [premiers pas](first-steps.md).

`init.sh` écrit `.env` avec une nouvelle valeur aléatoire pour chaque secret. Il n'écrase jamais une valeur existante.

> Sauvegardez `.env`. Sans son `SLD_SECRET_VAULT`, les identifiants cloud de la base de données ne peuvent plus être lus.

Pour construire les images à partir des sources au lieu de les télécharger, lancez `docker compose up -d --build`.

## Le mettre sur un domaine

Le portail écoute sur `127.0.0.1:3110`, et aucun autre service n'est publié. Placez devant lui un reverse proxy avec TLS et indiquez son adresse à la plateforme :

```sh
# .env
SLD_PUBLIC_URL=https://cloudstack.example.com
```

Avec Caddy, toute la configuration tient en ceci :

```text
cloudstack.example.com {
    reverse_proxy 127.0.0.1:3110
}
```

Relancez `docker compose up -d`. Avec une adresse `https`, le cookie de session n'est envoyé que par TLS.

## Paramètres

| Variable | Par défaut | Ce que c'est |
| --- | --- | --- |
| `SLD_PUBLIC_URL` | `http://localhost:3110` | L'adresse que les utilisateurs ouvrent |
| `SLD_WEB_BIND` | `127.0.0.1:3110` | Où le portail écoute |
| `SLD_VERSION` | `4.0.0` | Version des images |
| `SLD_REGISTRY` | `d10s0vsky` | Votre propre registry, si vous faites un miroir des images |

Pour tout le reste, comme l'authentification unique (SSO) ou les clusters privés, ajoutez un `compose.override.yaml` et nommez-le en dernier dans `COMPOSE_FILE`. Voir [configuration](configuration.md).

## Sauvegarder et mettre à niveau

```sh
docker compose exec postgres pg_dump -U cloudstack cloudstack > cloudstack.sql
docker compose cp remote-state:/data ./states
```

Pour mettre à niveau, sauvegardez, changez `SLD_VERSION` et lancez `docker compose up -d`. L'API migre la base de données au démarrage.
