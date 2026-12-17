# Blueprints

Ready-made stacks that the **Blueprints** page of the portal offers. Each folder is a normal
stack: it can also be added by hand, from this repository or from a copy in yours.

| Folder | Creates |
| --- | --- |
| `aws_private_bucket` | A private, encrypted and versioned S3 bucket |
| `aws_static_site` | A private S3 bucket behind CloudFront, served over HTTPS |
| `azure_storage` | A resource group with a storage account and a private container |
| `gcp_web_service` | A container on Cloud Run |
| `k8s_web_app` | A Deployment and a Service, as a Helm chart |

They create resources in your account, and your provider bills for them. Run a plan first.

Left out because they cost extra: your own encryption keys, and a web application firewall in front
of the static site.

To add one: the folder here, its entry in `web/features/blueprints/lib/starters.ts` and its texts
in `web/messages/*/blueprints.ts`.
