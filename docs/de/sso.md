# Single Sign-on

Leute melden sich mit Google oder Microsoft Entra ID an. Ein Anbieter erscheint auf der Anmeldeseite, wenn alle seine Werte gesetzt sind.

## Wer hineinkommt

`SLD_SSO_SIGNUP` entscheidet, was mit einer Adresse ohne Konto geschieht:

- `false`, der Standard der Installer: Sie wird abgelehnt. Lege die Person zuerst an oder lade sie ein.
- `true`: Es wird ein Konto angelegt. Es kann seinen eigenen Workspace erstellen und kommt nur in deinen, wenn jemand es einlädt.

Ein Konto wird nur dann über seine E-Mail-Adresse zugeordnet, wenn der Anbieter angibt, dass die E-Mail verifiziert ist.

## Google

1. Öffne in der Google-Cloud-Konsole **APIs & Services → Credentials** und erstelle einen OAuth-Client vom Typ *Web application*.
2. Füge die Redirect-URI `https://cloudstack.example.com/auth/google/callback` hinzu.
3. Setze in der API:

```sh
SLD_SSO_WEB_URL=https://cloudstack.example.com
SLD_SSO_GOOGLE_CLIENT_ID=...
SLD_SSO_GOOGLE_CLIENT_SECRET=...
```

Die Installer setzen `SLD_SSO_WEB_URL` bereits aus der öffentlichen Adresse.

## Microsoft Entra ID

1. Öffne im Azure-Portal **Microsoft Entra ID → App registrations → New registration**. Wähle *Single tenant*.
2. Füge die *Web*-Redirect-URI `https://cloudstack.example.com/auth/entra/callback` hinzu.
3. Erstelle unter **Certificates & secrets** ein Client Secret und kopiere seinen Wert.
4. Füge unter **Token configuration** den optionalen Claim `email` zum ID-Token hinzu. Füge im Manifest außerdem den optionalen Claim `xms_edov` hinzu, der angibt, dass die Domain der E-Mail verifiziert ist. Ohne ihn kann eine erste Anmeldung keinem Konto zugeordnet werden.
5. Setze in der API:

```sh
SLD_SSO_ENTRA_TENANT_ID=...
SLD_SSO_ENTRA_CLIENT_ID=...
SLD_SSO_ENTRA_CLIENT_SECRET=...
```

Die Anwendung verlangt `openid`, `profile`, `email` und `User.Read`. Letzteres liest nur das Profilfoto. Wenn dein Tenant nicht erlaubt, dass Benutzer Apps zustimmen, muss ein Administrator es einmal erteilen.

## Auf Kubernetes

```sh
kubectl -n cloudstack create secret generic cloudstack-sso \
  --from-literal=SLD_SSO_GOOGLE_CLIENT_ID=... \
  --from-literal=SLD_SSO_GOOGLE_CLIENT_SECRET=...
```

```yaml
api:
  extraEnvFrom: [{secretRef: {name: cloudstack-sso}}]
```
