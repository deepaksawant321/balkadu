# Starts the nightly job. Cloud Scheduler calls the Cloud Run Admin API as its own service account.

resource "google_cloud_run_v2_job_iam_member" "scheduler_runs_maintenance" {
  name     = google_cloud_run_v2_job.maintenance.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.scheduler.email}"
}

resource "google_cloud_scheduler_job" "nightly" {
  name        = "${local.prefix}-nightly"
  region      = var.region
  description = "Nightly maintenance: due deletions, retention, reminders, weekly reports"
  schedule    = var.nightly_schedule
  time_zone   = "Asia/Kolkata"

  retry_config {
    retry_count = 1
  }

  http_target {
    http_method = "POST"
    uri         = "https://run.googleapis.com/v2/projects/${var.project_id}/locations/${var.region}/jobs/${google_cloud_run_v2_job.maintenance.name}:run"

    oauth_token {
      service_account_email = google_service_account.scheduler.email
    }
  }

  depends_on = [google_project_service.apis, google_cloud_run_v2_job_iam_member.scheduler_runs_maintenance]
}

resource "google_cloud_run_v2_job_iam_member" "scheduler_runs_dispatch" {
  name     = google_cloud_run_v2_job.dispatch.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.scheduler.email}"
}

# Parent alerts (a safety case, a PIN lockout) should not wait for the night.
resource "google_cloud_scheduler_job" "dispatch" {
  name        = "${local.prefix}-dispatch"
  region      = var.region
  description = "Send queued parent alerts"
  schedule    = var.dispatch_schedule
  time_zone   = "Asia/Kolkata"

  retry_config {
    retry_count = 0
  }

  http_target {
    http_method = "POST"
    uri         = "https://run.googleapis.com/v2/projects/${var.project_id}/locations/${var.region}/jobs/${google_cloud_run_v2_job.dispatch.name}:run"

    oauth_token {
      service_account_email = google_service_account.scheduler.email
    }
  }

  depends_on = [google_project_service.apis, google_cloud_run_v2_job_iam_member.scheduler_runs_dispatch]
}
