# Single sign-on

As pessoas entram com Google ou Microsoft Entra ID. Um provedor aparece na página de login quando todos os seus valores estão definidos.

## Quem entra

`SLD_SSO_SIGNUP` decide o que acontece com um endereço que não tem conta:

- `false`, o padrão dos instaladores: ele é recusado. Crie a conta ou convide a pessoa antes.
- `true`: uma conta é criada. Ela pode criar o próprio workspace e só entra no seu quando alguém a convida.

Uma conta só é associada pelo e-mail quando o provedor diz que o e-mail está verificado.

## Google

1. No console do Google Cloud, abra **APIs & Services → Credentials** e crie um cliente OAuth do tipo *Web application*.
2. Adicione o redirect URI `https://cloudstack.example.com/auth/google/callback`.
3. Defina na API:

```sh
SLD_SSO_WEB_URL=https://cloudstack.example.com
SLD_SSO_GOOGLE_CLIENT_ID=...
SLD_SSO_GOOGLE_CLIENT_SECRET=...
```

Os instaladores já definem `SLD_SSO_WEB_URL` a partir do endereço público.

## Microsoft Entra ID

1. No portal do Azure, abra **Microsoft Entra ID → App registrations → New registration**. Escolha *Single tenant*.
2. Adicione o redirect URI *Web* `https://cloudstack.example.com/auth/entra/callback`.
3. Em **Certificates & secrets**, crie um client secret e copie o valor dele.
4. Em **Token configuration**, adicione a claim opcional `email` ao ID token. No manifest, adicione também a claim opcional `xms_edov`, que indica que o domínio do e-mail está verificado. Sem ela, um primeiro login não pode ser associado a uma conta.
5. Defina na API:

```sh
SLD_SSO_ENTRA_TENANT_ID=...
SLD_SSO_ENTRA_CLIENT_ID=...
SLD_SSO_ENTRA_CLIENT_SECRET=...
```

O aplicativo pede `openid`, `profile`, `email` e `User.Read`. O último apenas lê a foto do perfil. Se o seu tenant não deixa as pessoas darem consentimento a apps, um administrador precisa concedê-lo uma vez.

## No Kubernetes

```sh
kubectl -n cloudstack create secret generic cloudstack-sso \
  --from-literal=SLD_SSO_GOOGLE_CLIENT_ID=... \
  --from-literal=SLD_SSO_GOOGLE_CLIENT_SECRET=...
```

```yaml
api:
  extraEnvFrom: [{secretRef: {name: cloudstack-sso}}]
```
