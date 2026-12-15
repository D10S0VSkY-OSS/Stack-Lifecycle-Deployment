# cloud-stack-web

App agéntica generada con `bun run new:app` (workbench + chat +
cliente de API tipado).

## API

El navegador nunca habla con la API: el proxy BFF `app/api/[...path]/route.ts`
reenvía solo `/api/v2/**` a `API_BASE_URL` (`.env.local`) con el token de la
cookie de sesión. Los clientes viven en cada feature (`features/*/lib/api.ts`).
