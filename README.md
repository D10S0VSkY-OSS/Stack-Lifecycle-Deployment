<p align="center">
  <img src="img/logo.png" alt="" width="80" height="80">
</p>
<h1 align="center">Cloud Stack</h1>
<p align="center">
  Deploy, govern, secure and pay for your<br>
  infrastructure from one portal that runs on your own machines.
</p>
<p align="center">
  <a href="https://docs.cloudstack.kiboup.com/">Documentation</a> ·
  <a href="#install">Install</a> ·
  <a href="https://docs.cloudstack.kiboup.com/editions.html">Editions</a> ·
  <a href="docs/upgrade.md">Upgrade from 3.x</a>
</p>
<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-black" alt="License: Apache 2.0"></a>
  <a href="https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/releases"><img src="https://img.shields.io/github/v/release/D10S0VSkY-OSS/Stack-Lifecycle-Deployment?color=black" alt="Latest release"></a>
  <a href="https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/stargazers"><img src="https://img.shields.io/github/stars/D10S0VSkY-OSS/Stack-Lifecycle-Deployment?color=black" alt="Stars"></a>
</p>

> **Stack Lifecycle Deployment (SLD) is now Cloud Stack.** It is the same project with a new name. The repository keeps its address so that existing links and references still work, and the images and settings keep the `sld-` and `SLD_` prefixes.

![The deployments list, with the state of each one](docs/assets/img/deploys.jpg)

## What it does

- **Deployments** from Git with Terraform, OpenTofu, Terragrunt, Pulumi, CloudFormation, CDK, Ansible, Helm and Kustomize: plan, approve, apply and destroy, with a live log and the history of every run.
- **Forms** made from the variables of the stack, or values from a file or JSON.
- **Workflows** with dependencies, conditions and approvals. The outputs of one step feed the next.
- **Schedules and drift**: start and stop environments on a timetable, and find what changed outside your code.
- **Providers**: AWS, Google Cloud, Azure, Kubernetes, VMware vSphere, servers over SSH and custom ones.
- **Access**: workspaces, projects and environments with a role in each, and single sign-on with Google or Microsoft Entra ID.
- **FinOps**: cost estimates before the apply, budgets, spend and savings recommendations.
- **Kubernetes**: workloads, logs, events, Helm releases and server-side apply.
- **Security and governance** (Pro): account posture, IaC scans, scheduled policies and OPA rules that can stop a deployment.
- **Assistant**: reads what your role reads and asks before it acts. Bring a Claude or ChatGPT subscription, or an API key.
- **API, terminal client and MCP**: everything the portal does, for your scripts and your own agents.

## Install

```sh
git clone https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment.git
cd Stack-Lifecycle-Deployment/deploy/compose
./init.sh light        # or: ./init.sh pro
docker compose up -d
docker compose exec api python first_admin.py
```

Open <http://localhost:3110> and follow the [first steps](docs/first-steps.md).

| Where | How |
| --- | --- |
| One machine | [Docker Compose](docs/install-compose.md) |
| Kubernetes | [Helm chart](docs/install-kubernetes.md) |
| Google Cloud | [Cloud Run](docs/deploy-gcp.md) |
| AWS | [ECS on Fargate](docs/deploy-aws.md) |
| Azure | [Container Apps](docs/deploy-azure.md) |

## Two editions, one code

| | Light | Pro |
| --- | --- | --- |
| Services | 8 | 11 |
| Deployments, workflows, schedules, FinOps, assistant | Yes | Yes |
| Security scans, governance policies, OPA | No | Yes |
| Queue | Redis | RabbitMQ |

Both are open source and use the same images. You can [change from one to the other](docs/editions.md#change-edition) and keep your data.

## Repository

| Path | What it is |
| --- | --- |
| `web/` | The portal (Next.js) |
| `sld-api-backend/` | The API (FastAPI), organised by business area: [architecture](docs/architecture.md) |
| `sld-worker/` | Runs the IaC engines |
| `sld-remote-state/` | Terraform state backend |
| `sld-mcp/` | Read-only MCP server |
| `sld-scanner/` | Scans and governance policies (Pro) |
| `sld-cli/` | Terminal client (Go) |
| `deploy/` | Docker Compose, Helm and Terraform |
| `play-with-sld/` | Development environment, with emulated clouds |
| `examples/` | A sample stack for every engine |
| `docs/` | The documentation site |

## Contribute

Fork the project, make your change in a branch and open a pull request. [DEVELOP.md](DEVELOP.md) explains how to run it from the source. Report vulnerabilities [in private](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/security/advisories/new).

## License

[Apache License 2.0](LICENSE). Releases up to 3.6 were published under the [MIT license](LICENSES/MIT-3.6-and-earlier.txt), and stay under it. Third-party marks and code are in [NOTICE](NOTICE).

Created and maintained by Diego Hernan La Falce ([D10S0VSkY-OSS](https://github.com/D10S0VSkY-OSS)), diego.lafalce@kiboup.com.
