# gcp-storage-bucket

An empty, private Google Cloud Storage bucket. Real GCP, not LocalStack, at no cost:
Cloud Storage bills stored data and operations, and this bucket stays empty
(`us-central1` is also inside the Always Free tier).

## What it creates

- `google_storage_bucket`: `<name_prefix>-<8 hex>`, regional, STANDARD class,
  uniform bucket-level access, public access prevention enforced, `force_destroy`.

```mermaid
flowchart LR
  worker[kiboUp Cloudstack AI worker] -->|service account key| GCS[(Cloud Storage bucket, empty and private)]
```

## Inputs

| Name | Default | Notes |
|---|---|---|
| `name_prefix` | `sld-poc` | a random suffix is added |
| `region` | `us-central1` | keep a free-tier region |
| `project_id` | `""` | empty: the project in the account's key |

## Outputs

`bucket_name`, `bucket_url`.

## Permissions

The cloud account's service account needs `roles/storage.admin` on the project
(or a custom role with `storage.buckets.create/get/update/delete`), and the
Cloud Storage API enabled (it is by default).

## Deploy

Stack name must start with `gcp` (for example `gcp-storage-bucket`), engine
Terraform, project path `gcp-storage-bucket`. Bind the GCP cloud account to the
project and environment you deploy to.
