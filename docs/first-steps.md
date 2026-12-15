# First steps

From an empty install to a first deployment, in five steps.

## 1. Create the administrator

Run it inside the API container. It asks for the password, and the platform refuses it once an administrator exists.

```sh
docker compose exec api python first_admin.py                              # Docker Compose
kubectl -n cloudstack exec -it deploy/cloudstack-api -- python first_admin.py   # Kubernetes
```

Sign in as `admin`.

## 2. Create a workspace

The portal asks for it the first time. A workspace holds projects, and each project has environments, such as `dev` and `prod`.

## 3. Connect an account

In **Providers**, add an AWS, Google Cloud, Azure, Kubernetes, SSH or vSphere account and bind it to an environment. Its secrets are encrypted before they are stored, and the API never returns them.

## 4. Add a stack

A stack is a folder in a Git repository. In **Stacks**, give the repository, the branch, the folder and the engine. The name starts with the provider: `aws_`, `gcp_`, `azure_`, `k8s_`, `vps_`, `vsphere_` or `custom_`.

A Terraform folder needs a `variables.tf`: the deployment form is made from it.

## 5. Deploy

In **Deployments**, choose the stack, the project and the environment, fill in the form and run a plan. Review it, then apply. The log is live, and **Destroy** removes what was created.

There are sample stacks for every engine in [`examples/`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/examples/localstack).
