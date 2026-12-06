locals {
  prefix = "balkadu-${var.env_name}"
  origin = "https://${var.domain}"
}

resource "google_project_service" "apis" {
  for_each = toset([
    "aiplatform.googleapis.com",
    "artifactregistry.googleapis.com",
    "cloudscheduler.googleapis.com",
    "compute.googleapis.com",
    "iam.googleapis.com",
    "logging.googleapis.com",
    "monitoring.googleapis.com",
    "redis.googleapis.com",
    "run.googleapis.com",
    "secretmanager.googleapis.com",
    "servicenetworking.googleapis.com",
    "sqladmin.googleapis.com",
  ])
  service            = each.value
  disable_on_destroy = false
}

# ---- images ------------------------------------------------------------------------------------
resource "google_artifact_registry_repository" "images" {
  location      = var.region
  repository_id = local.prefix
  format        = "DOCKER"
  description   = "BALKADU web and API images"

  # A tag cannot be moved to a different image later: what was tested is what runs.
  docker_config {
    immutable_tags = true
  }

  depends_on = [google_project_service.apis]
}

# ---- identities (one per workload, each with only what it needs) -------------------------------
resource "google_service_account" "api" {
  account_id   = "${local.prefix}-api"
  display_name = "BALKADU API, migration and nightly jobs"
  depends_on   = [google_project_service.apis]
}

resource "google_service_account" "web" {
  account_id   = "${local.prefix}-web"
  display_name = "BALKADU web"
  depends_on   = [google_project_service.apis]
}

resource "google_service_account" "scheduler" {
  account_id   = "${local.prefix}-sched"
  display_name = "Starts the nightly job"
  depends_on   = [google_project_service.apis]
}

resource "google_project_iam_member" "api_roles" {
  for_each = toset([
    "roles/aiplatform.user", # Vertex AI with the service account's identity: no API key anywhere
    "roles/logging.logWriter",
    "roles/monitoring.metricWriter",
    "roles/cloudtrace.agent",
  ])
  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.api.email}"
}

resource "google_project_iam_member" "web_roles" {
  for_each = toset(["roles/logging.logWriter", "roles/monitoring.metricWriter"])
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.web.email}"
}
