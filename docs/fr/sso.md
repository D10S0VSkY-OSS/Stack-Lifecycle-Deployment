# Authentification unique (SSO)

Les utilisateurs se connectent avec Google ou Microsoft Entra ID. Un fournisseur apparaît sur la page de connexion lorsque toutes ses valeurs sont définies.

## Qui peut entrer

`SLD_SSO_SIGNUP` décide de ce qui se passe avec une adresse qui n'a pas de compte :

- `false`, valeur par défaut des installeurs : elle est refusée. Créez ou invitez d'abord la personne.
- `true` : un compte est créé. Il peut créer son propre workspace, et n'entre dans le vôtre que lorsque quelqu'un l'y invite.

Un compte n'est associé par son email que lorsque le fournisseur indique que cet email est vérifié.

## Google

1. Dans la console Google Cloud, ouvrez **APIs & Services → Credentials** et créez un client OAuth de type *Web application*.
2. Ajoutez l'URI de redirection `https://cloudstack.example.com/auth/google/callback`.
3. Définissez dans l'API :

```sh
SLD_SSO_WEB_URL=https://cloudstack.example.com
SLD_SSO_GOOGLE_CLIENT_ID=...
SLD_SSO_GOOGLE_CLIENT_SECRET=...
```

Les installeurs définissent déjà `SLD_SSO_WEB_URL` à partir de l'adresse publique.

## Microsoft Entra ID

1. Dans le portail Azure, ouvrez **Microsoft Entra ID → App registrations → New registration**. Choisissez *Single tenant*.
2. Ajoutez l'URI de redirection *Web* `https://cloudstack.example.com/auth/entra/callback`.
3. Dans **Certificates & secrets**, créez un client secret et copiez sa valeur.
4. Dans **Token configuration**, ajoutez la claim facultative `email` au token d'ID. Dans le manifeste, ajoutez aussi la claim facultative `xms_edov`, qui indique que le domaine de l'email est vérifié. Sans elle, une première connexion ne peut pas être associée à un compte.
5. Définissez dans l'API :

```sh
SLD_SSO_ENTRA_TENANT_ID=...
SLD_SSO_ENTRA_CLIENT_ID=...
SLD_SSO_ENTRA_CLIENT_SECRET=...
```

L'application demande `openid`, `profile`, `email` et `User.Read`. Cette dernière ne lit que la photo de profil. Si votre tenant ne permet pas aux utilisateurs de consentir aux applications, un administrateur doit l'accorder une fois.

## Sur Kubernetes

```sh
kubectl -n cloudstack create secret generic cloudstack-sso \
  --from-literal=SLD_SSO_GOOGLE_CLIENT_ID=... \
  --from-literal=SLD_SSO_GOOGLE_CLIENT_SECRET=...
```

```yaml
api:
  extraEnvFrom: [{secretRef: {name: cloudstack-sso}}]
```
