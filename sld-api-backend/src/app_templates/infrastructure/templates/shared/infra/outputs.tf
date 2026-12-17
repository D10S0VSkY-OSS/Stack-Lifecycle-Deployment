output "url" {
  value = google_cloud_run_v2_service.this.uri
}

output "google_cloud" {
  description = "Paste it in GitHub as the repository variable GOOGLE_CLOUD. It is not a secret."
  value = jsonencode({
    provider        = google_iam_workload_identity_pool_provider.github.name
    service_account = google_service_account.deployer.email
    project         = data.google_project.this.project_id
    region          = var.region
    service         = google_cloud_run_v2_service.this.name
    image           = "${var.region}-docker.pkg.dev/${data.google_project.this.project_id}/${google_artifact_registry_repository.this.repository_id}/app"
  })
}
