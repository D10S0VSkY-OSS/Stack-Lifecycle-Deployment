# Single sign-on

Las personas inician sesión con Google o Microsoft Entra ID. Un proveedor aparece en la página de inicio de sesión cuando todos sus valores están definidos.

## Quién entra

`SLD_SSO_SIGNUP` decide qué ocurre con una dirección que no tiene cuenta:

- `false`, el valor por defecto de los instaladores: se rechaza. Crea o invita antes a la persona.
- `true`: se crea una cuenta. Puede crear su propio workspace, y entra en el tuyo solo cuando alguien la invita.

Una cuenta se asocia por su email solo cuando el proveedor indica que ese email está verificado.

## Google

1. En la consola de Google Cloud, abre **APIs & Services → Credentials** y crea un cliente OAuth de tipo *Web application*.
2. Añade la redirect URI `https://cloudstack.example.com/auth/google/callback`.
3. Define en la API:

```sh
SLD_SSO_WEB_URL=https://cloudstack.example.com
SLD_SSO_GOOGLE_CLIENT_ID=...
SLD_SSO_GOOGLE_CLIENT_SECRET=...
```

Los instaladores ya definen `SLD_SSO_WEB_URL` a partir de la dirección pública.

## Microsoft Entra ID

1. En el portal de Azure, abre **Microsoft Entra ID → App registrations → New registration**. Elige *Single tenant*.
2. Añade la redirect URI *Web* `https://cloudstack.example.com/auth/entra/callback`.
3. En **Certificates & secrets**, crea un client secret y copia su valor.
4. En **Token configuration**, añade el claim opcional `email` al ID token. En el manifest, añade también el claim opcional `xms_edov`, que indica que el dominio del email está verificado. Sin él, un primer inicio de sesión no se puede asociar a una cuenta.
5. Define en la API:

```sh
SLD_SSO_ENTRA_TENANT_ID=...
SLD_SSO_ENTRA_CLIENT_ID=...
SLD_SSO_ENTRA_CLIENT_SECRET=...
```

La aplicación pide `openid`, `profile`, `email` y `User.Read`. Este último solo lee la foto de perfil. Si tu tenant no deja que las personas den su consentimiento a aplicaciones, un administrador tiene que concederlo una vez.

## En Kubernetes

```sh
kubectl -n cloudstack create secret generic cloudstack-sso \
  --from-literal=SLD_SSO_GOOGLE_CLIENT_ID=... \
  --from-literal=SLD_SSO_GOOGLE_CLIENT_SECRET=...
```

```yaml
api:
  extraEnvFrom: [{secretRef: {name: cloudstack-sso}}]
```
