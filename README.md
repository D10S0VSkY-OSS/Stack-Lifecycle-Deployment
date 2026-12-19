<p align="center">
  <img src="docs/assets/mark.svg" alt="" width="80" height="80">
</p>
<h1 align="center">kiboUp Cloudstack AI</h1>
<p align="center">
  The open source infrastructure portal with an AI assistant built in.<br>
  Deploy, secure and control the cost of your cloud, on your own machines.
</p>
<p align="center">
  <a href="https://docs.cloudstack.kiboup.com/">Documentation</a> ·
  <a href="#install">Install</a> ·
  <a href="#ai-that-proposes-you-decide">AI</a> ·
  <a href="https://docs.cloudstack.kiboup.com/editions.html">Editions</a> ·
  <a href="docs/upgrade.md">Upgrade from 3.x</a>
</p>
<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-black" alt="License: Apache 2.0"></a>
  <a href="https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/releases"><img src="https://img.shields.io/github/v/release/D10S0VSkY-OSS/Stack-Lifecycle-Deployment?color=black" alt="Latest release"></a>
  <a href="https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/stargazers"><img src="https://img.shields.io/github/stars/D10S0VSkY-OSS/Stack-Lifecycle-Deployment?color=black" alt="Stars"></a>
</p>

<p align="center">
  <a href="https://youtu.be/Jl1LwHtXHNo"><img src="docs/assets/img/video.png" alt="Watch the kiboUp Cloudstack AI video on YouTube" width="720"></a><br>
  <a href="https://youtu.be/Jl1LwHtXHNo">Watch the video</a> (1 minute) · <a href="https://youtu.be/a0DVS2evycA">en español</a>
</p>

> **New name.** kiboUp Cloudstack AI is the project you knew as Stack Lifecycle Deployment (SLD) and Cloud Stack. The repository, the images and your data stay the same. The portal and the documentation still say Cloud Stack in some places.

## AI that proposes, you decide

**Kiboop**, the assistant, knows your deployments, logs, costs and findings, and sees only what your role can see.

| Ask it to | What you get |
| --- | --- |
| **Explain** a chart, a plan or a failed run | The cause first, then what to check, from your real data |
| **Draw** a new chart | A chart you can add to your dashboard |
| **Review** costs, drift or security findings | What matters, and one next step |
| **Create** infrastructure from a sentence \* | A Terraform stack to review before anything is applied |

<p align="center">
  <img src="docs/assets/img/kiboop-explains.jpg" alt="Kiboop explains how long each kind of run takes and what to review" width="49%">
  <img src="docs/assets/img/kiboop-chart.jpg" alt="Kiboop draws a bar chart of the runs per day, with a button to add it to the dashboard" width="49%">
</p>

- **It cannot apply or destroy.** Its access is read-only: applying always waits for your click, and runs with your session and under your name. [Why](docs/adr/0001-the-assistant-proposes-the-person-executes.md).
- **Bring your own model**: a Claude or ChatGPT subscription, an Anthropic or OpenAI API key, or an Anthropic-compatible gateway. [Connect it](docs/assistant.md).
- **Use your own agent**: the read-only [MCP server](docs/api.md#mcp) gives it the same data.

\* *Create with Kiboop* is in `master` and is not part of version 4.0.0.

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
| AI assistant and MCP | Yes | Yes |
| Deployments, workflows, schedules, FinOps | Yes | Yes |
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
| `sld-mcp/` | Read-only MCP server, for Kiboop and your own agents |
| `sld-scanner/` | Scans and governance policies (Pro) |
| `sld-cli/` | Terminal client (Go) |
| `deploy/` | Docker Compose, Helm and Terraform |
| `play-with-sld/` | Development environment, with emulated clouds |
| `examples/` | A sample stack for every engine |
| `docs/` | The documentation site |

## Contribute

[CONTRIBUTING.md](CONTRIBUTING.md) explains how to send a change and [ROADMAP.md](ROADMAP.md) what comes next. Report vulnerabilities [in private](SECURITY.md).

## License

[Apache License 2.0](LICENSE). Releases up to 3.6 were published under the [MIT license](LICENSES/MIT-3.6-and-earlier.txt), and stay under it. Third-party marks and code are in [NOTICE](NOTICE).

Created and maintained by Diego Hernan La Falce ([D10S0VSkY-OSS](https://github.com/D10S0VSkY-OSS)), diego.lafalce@kiboup.com.
