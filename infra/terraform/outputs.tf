output "lb_ip" {
  description = "Point an A record for the domain at this address, then wait for the certificate to become ACTIVE."
  value       = google_compute_global_address.lb.address
}

output "image_repository" {
  description = "Push the api and web images here (tag them <this>/api:<tag> and <this>/web:<tag>)."
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.images.repository_id}"
}

output "migrate_job" {
  description = "Run before each rollout: gcloud run jobs execute <name> --region <region> --wait"
  value       = google_cloud_run_v2_job.migrate.name
}

output "maintenance_job" {
  value = google_cloud_run_v2_job.maintenance.name
}

output "dispatch_job" {
  value = google_cloud_run_v2_job.dispatch.name
}

output "api_service" {
  value = google_cloud_run_v2_service.api.name
}

output "web_service" {
  value = google_cloud_run_v2_service.web.name
}

output "database_instance" {
  value = google_sql_database_instance.main.name
}
