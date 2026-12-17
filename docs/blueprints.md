# Blueprints

A blueprint is an infrastructure piece that is ready to deploy: somebody prepared it once, and the rest of the team fills in a form.

## Deploy one

1. Open **Stacks → Blueprints** and search, or open **Filters**: source, provider and engine.
2. Choose a card and press **Deploy**. Its form opens.
3. Choose the project and the environment, fill in the form and run a plan. Review it, then apply.

## What you see

| Source | What it holds |
| --- | --- |
| New application | A starter application: it creates its repository, its infrastructure and its automatic deployment |
| From your team | The stacks of the workspace that you may see |
| From the platform | Blueprints that come with the platform. Choosing one adds it to your stacks, open to every project |
| Workflow | [Workflows](workflows.md) with their steps already connected |

Those from the platform need permission to add stacks and to deploy.

## Blueprints that come with the platform

| Blueprint | What it creates |
| --- | --- |
| `aws_private_bucket` | A private, encrypted S3 bucket with versions |
| `aws_static_site` | A private S3 bucket behind CloudFront, over HTTPS |
| `azure_storage` | A storage account with a private container, closed except to the addresses you list |
| `gcp_web_service` | A container on Cloud Run, private unless you say otherwise |
| `k8s_web_app` | A Deployment and a Service |

They create resources in your account, and your provider bills for them. Their code is in [`blueprints/`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/blueprints): to change one, copy the folder to a repository of yours and add it as a stack. The platform needs to reach github.com to read them.

## Create an application

Four to start from: a Next.js website, an API in Python, an API in Node and static pages. Today they go to GitHub and to Google Cloud Run.

1. In **Integrations**, add a GitHub token. A classic one needs the `repo` and `workflow` scopes; a fine-grained one, write access to Administration, Contents and Workflows.
2. Choose the application, press **Create application** and give it a name. The platform creates a private repository with the code in `app/` and the Terraform in `infra/`, and adds `infra/` as the stack `gcp-<name>`.
3. Deploy that stack. The service answers with a sample page.
4. Copy the output `google_cloud` of the deployment. In GitHub, create with it the Actions **variable** `GOOGLE_CLOUD`. It is not a secret.
5. Run the **Deploy** workflow. From then on, each push to `app/` deploys the application.

GitHub enters Google with its own identity, only from that repository and its main branch: no key is stored. The service is private until you turn on `public`.

- Whoever creates it needs permission to add stacks and to read integrations.
- The Google Cloud account needs permission to enable APIs and to manage Cloud Run, Artifact Registry, service accounts and identity pools.
- The token also goes to the worker in each deployment that clones a repository of that host. Use one for the platform alone, limited to the organization where it creates.
- If something fails halfway, the repository is not deleted: the message gives its address and the step that failed.

## Publish your own

Every stack is a blueprint. Put each one in a folder of a Git repository, then use **Import from Git** to register several at once. To make it easy to choose and fill in:

- Write a description, and pick an icon and tags: the search reads them.
- On the page of the stack, arrange its form: sections, labels, help, lists of values and defaults.
- Choose which projects may use it.
