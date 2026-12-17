# First steps

From an empty install to a first deployment, in five steps.

## 1. Create the administrator

Open the portal. On a new install it asks you to create the administrator, owner of everything, and then a guide takes you to your first deployment in five steps. The page closes for good once a user exists.

Without a browser, run it inside the API container. It asks for the password and creates `admin`.

```sh
docker compose exec api python first_admin.py                              # Docker Compose
kubectl -n cloudstack exec -it deploy/cloudstack-api -- python first_admin.py   # Kubernetes
```

When the install is not on `localhost`, the page also asks for a setup code, so nobody claims it before you. Get it on the server:

```sh
docker compose exec api python -m src.identity.infrastructure.setup_code
```

Without shell access to the container, derive it from the install's secret:

```sh
printf first-administrator | openssl dgst -sha256 -hmac "$SLD_SECRET_KEY" -r | cut -c1-20
```

## 2. Name your project

The guide asks for it: a project holds your deployments and has environments, such as `dev` and `prod`. Connecting Git comes next and is optional: a public repository needs nothing. The sections below are the same steps, without the guide.

## 3. Connect an account

In **Providers**, add an AWS, Google Cloud, Azure, Kubernetes, SSH or vSphere account and bind it to an environment. Its secrets are encrypted before they are stored, and the API never returns them.

## 4. Add a stack

A stack is a folder in a Git repository. In **Stacks**, give the repository, the branch, the folder and the engine. The name starts with the provider: `aws_`, `gcp_`, `azure_`, `k8s_`, `vps_`, `vsphere_` or `custom_`.

A Terraform folder needs a `variables.tf`: the deployment form is made from it.

## 5. Deploy

In **Deployments**, choose the stack, the project and the environment, fill in the form and run a plan. Review it, then apply. The log is live, and **Destroy** removes what was created.

There are sample stacks for every engine in [`examples/`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/examples/localstack).
