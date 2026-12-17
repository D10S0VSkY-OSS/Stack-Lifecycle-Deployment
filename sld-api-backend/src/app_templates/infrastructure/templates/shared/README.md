# __APP_NAME__

| Folder | What it holds |
|---|---|
| `app/` | The application and its Dockerfile |
| `infra/` | Terraform: Cloud Run, its image registry and the access of GitHub |
| `.github/workflows/deploy.yml` | Builds `app/` and deploys it on each push to `__BRANCH__` |

## First deployment

1. Deploy `infra/`. The service answers with a sample page.
2. Copy its output `google_cloud`.
3. In GitHub, open Settings, Secrets and variables, Actions, **Variables**. Create `GOOGLE_CLOUD` with that value. It is not a secret.
4. In **Actions**, open the workflow and press **Run workflow**. Your application replaces the sample page.

From then on, each push to `__BRANCH__` that changes `app/` deploys it.

The service is private until you set `public` to true in `infra/`.

## Run it on your machine

```
docker build -t __APP_NAME__ app
docker run --rm -p 8080:8080 __APP_NAME__
```

Open http://localhost:8080.
