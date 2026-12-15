# Single sign-on

People sign in with Google or Microsoft Entra ID. A provider appears on the sign-in page when all its values are set.

## Who gets in

`SLD_SSO_SIGNUP` decides what happens with an address that has no account:

- `false`, the default of the installers: it is refused. Create or invite the person first.
- `true`: an account is created. It can create its own workspace, and enters yours only when someone invites it.

An account is matched by its email only when the provider says that the email is verified.

## Google

1. In the Google Cloud console, open **APIs & Services → Credentials** and create an OAuth client of type *Web application*.
2. Add the redirect URI `https://cloudstack.example.com/auth/google/callback`.
3. Set in the API:

```sh
SLD_SSO_WEB_URL=https://cloudstack.example.com
SLD_SSO_GOOGLE_CLIENT_ID=...
SLD_SSO_GOOGLE_CLIENT_SECRET=...
```

The installers already set `SLD_SSO_WEB_URL` from the public address.

## Microsoft Entra ID

1. In the Azure portal, open **Microsoft Entra ID → App registrations → New registration**. Choose *Single tenant*.
2. Add the *Web* redirect URI `https://cloudstack.example.com/auth/entra/callback`.
3. In **Certificates & secrets**, create a client secret and copy its value.
4. In **Token configuration**, add the optional claim `email` to the ID token. In the manifest, also add the optional claim `xms_edov`, which says that the domain of the email is verified. Without it, a first sign-in cannot be matched to an account.
5. Set in the API:

```sh
SLD_SSO_ENTRA_TENANT_ID=...
SLD_SSO_ENTRA_CLIENT_ID=...
SLD_SSO_ENTRA_CLIENT_SECRET=...
```

The application asks for `openid`, `profile`, `email` and `User.Read`. The last one only reads the profile photo. If your tenant does not let people consent to apps, an administrator has to grant it once.

## On Kubernetes

```sh
kubectl -n cloudstack create secret generic cloudstack-sso \
  --from-literal=SLD_SSO_GOOGLE_CLIENT_ID=... \
  --from-literal=SLD_SSO_GOOGLE_CLIENT_SECRET=...
```

```yaml
api:
  extraEnvFrom: [{secretRef: {name: cloudstack-sso}}]
```
