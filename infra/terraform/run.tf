locals {
  # Plain settings shared by the API, the migration job and the nightly job (they all load the same settings).
  plain_env = {
    BALKADU_ENV                = var.app_env
    BALKADU_PUBLIC_APP_URL     = local.origin
    BALKADU_ALLOWED_ORIGINS    = jsonencode([local.origin])
    BALKADU_TRUSTED_PROXY_HOPS = "2" # Google Cloud load balancer in front
    BALKADU_REF_KEY_VERSION    = "1"
    BALKADU_AI_PROVIDER        = var.ai_provider
    BALKADU_AI_MODELS          = jsonencode(var.ai_models)
    BALKADU_GCP_PROJECT        = var.project_id
    BALKADU_GCP_LOCATION       = var.region
    BALKADU_ADMIN_API_ENABLED  = tostring(var.admin_api_enabled)
    BALKADU_SMS_PROVIDER       = "console" # no real provider exists yet: production will refuse to start
    BALKADU_EMAIL_PROVIDER     = "console"
  }

  # environment variable → secret name (see secrets.tf)
  secret_env = {
    BALKADU_OTP_PEPPER   = "otp-pepper"
    BALKADU_HASH_KEY     = "hash-key"
    BALKADU_REF_KEYS     = "ref-keys"
    BALKADU_DATABASE_URL = "database-url"
    BALKADU_REDIS_URL    = "redis-url"
  }
}

# ---- API -----------------------------------------------------------------------------------------
resource "google_cloud_run_v2_service" "api" {
  name                = "${local.prefix}-api"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER" # only the load balancer can reach it
  deletion_protection = var.deletion_protection

  template {
    service_account                  = google_service_account.api.email
    timeout                          = "300s" # progress streams stay open while a journey is made
    max_instance_request_concurrency = 40

    scaling {
      min_instance_count = var.api_min_instances
      max_instance_count = var.api_max_instances
    }

    vpc_access {
      egress = "ALL_TRAFFIC" # out through Cloud NAT
      network_interfaces {
        network    = google_compute_network.main.id
        subnetwork = google_compute_subnetwork.run.id
      }
    }

    containers {
      image = var.api_image

      ports {
        container_port = 8000
      }

      resources {
        limits   = { cpu = "1", memory = "1Gi" }
        cpu_idle = true
      }

      dynamic "env" {
        for_each = local.plain_env
        content {
          name  = env.key
          value = env.value
        }
      }

      dynamic "env" {
        for_each = local.secret_env
        content {
          name = env.key
          value_source {
            secret_key_ref {
              secret  = google_secret_manager_secret.app[env.value].secret_id
              version = "latest"
            }
          }
        }
      }

      startup_probe {
        http_get {
          path = "/api/health"
        }
        initial_delay_seconds = 5
        period_seconds        = 5
        failure_threshold     = 12
      }

      liveness_probe {
        http_get {
          path = "/api/health"
        }
        period_seconds = 30
      }
    }
  }

  depends_on = [
    google_secret_manager_secret_iam_member.api_reads,
    google_secret_manager_secret_version.app,
    google_project_iam_member.api_roles,
  ]
}

# ---- Web -----------------------------------------------------------------------------------------
resource "google_cloud_run_v2_service" "web" {
  name                = "${local.prefix}-web"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"
  deletion_protection = var.deletion_protection

  template {
    service_account                  = google_service_account.web.email
    max_instance_request_concurrency = 80

    scaling {
      min_instance_count = var.web_min_instances
      max_instance_count = var.web_max_instances
    }

    containers {
      image = var.web_image

      ports {
        container_port = 3000
      }

      resources {
        limits   = { cpu = "1", memory = "512Mi" }
        cpu_idle = true
      }

      startup_probe {
        http_get {
          path = "/manifest.webmanifest"
        }
        initial_delay_seconds = 2
        period_seconds        = 3
        failure_threshold     = 10
      }
    }
  }

  depends_on = [google_project_iam_member.web_roles]
}

# The services accept only load-balancer traffic (ingress above), but Cloud Run still needs a public
# invoker so the load balancer can call them. If your organisation blocks allUsers, use IAP or a
# service-to-service identity instead.
resource "google_cloud_run_v2_service_iam_member" "api_public" {
  name     = google_cloud_run_v2_service.api.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_cloud_run_v2_service_iam_member" "web_public" {
  name     = google_cloud_run_v2_service.web.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
}

# ---- Jobs: the same API image with a different command -------------------------------------------
# Migrations are forward-only and each file is recorded with its hash. The deploy pipeline runs this job
# before shifting traffic to a new revision (expand, then migrate, then contract).
resource "google_cloud_run_v2_job" "migrate" {
  name                = "${local.prefix}-migrate"
  location            = var.region
  deletion_protection = var.deletion_protection

  template {
    template {
      service_account = google_service_account.api.email
      max_retries     = 0
      timeout         = "1800s"

      vpc_access {
        egress = "ALL_TRAFFIC"
        network_interfaces {
          network    = google_compute_network.main.id
          subnetwork = google_compute_subnetwork.run.id
        }
      }

      containers {
        image   = var.api_image
        command = ["python", "-m", "balkadu.platform.migrate"]

        dynamic "env" {
          for_each = local.plain_env
          content {
            name  = env.key
            value = env.value
          }
        }

        dynamic "env" {
          for_each = local.secret_env
          content {
            name = env.key
            value_source {
              secret_key_ref {
                secret  = google_secret_manager_secret.app[env.value].secret_id
                version = "latest"
              }
            }
          }
        }
      }
    }
  }

  depends_on = [google_secret_manager_secret_iam_member.api_reads, google_secret_manager_secret_version.app]
}

# Due deletions, retention purges, reminders and weekly reports. Exit 0 ok, 1 some deletions failed, 2 crash.
resource "google_cloud_run_v2_job" "maintenance" {
  name                = "${local.prefix}-maintenance"
  location            = var.region
  deletion_protection = var.deletion_protection

  template {
    template {
      service_account = google_service_account.api.email
      max_retries     = 1
      timeout         = "3600s"

      vpc_access {
        egress = "ALL_TRAFFIC"
        network_interfaces {
          network    = google_compute_network.main.id
          subnetwork = google_compute_subnetwork.run.id
        }
      }

      containers {
        image   = var.api_image
        command = ["python", "-m", "balkadu.platform.maintenance"]

        dynamic "env" {
          for_each = local.plain_env
          content {
            name  = env.key
            value = env.value
          }
        }

        dynamic "env" {
          for_each = local.secret_env
          content {
            name = env.key
            value_source {
              secret_key_ref {
                secret  = google_secret_manager_secret.app[env.value].secret_id
                version = "latest"
              }
            }
          }
        }
      }
    }
  }

  depends_on = [google_secret_manager_secret_iam_member.api_reads, google_secret_manager_secret_version.app]
}

# Sends queued parent alerts between the nightly runs. Exit 0 ok, 1 a message used its last attempt, 2 crash.
resource "google_cloud_run_v2_job" "dispatch" {
  name                = "${local.prefix}-dispatch"
  location            = var.region
  deletion_protection = var.deletion_protection

  template {
    template {
      service_account = google_service_account.api.email
      max_retries     = 0
      timeout         = "600s"

      vpc_access {
        egress = "ALL_TRAFFIC"
        network_interfaces {
          network    = google_compute_network.main.id
          subnetwork = google_compute_subnetwork.run.id
        }
      }

      containers {
        image   = var.api_image
        command = ["python", "-m", "balkadu.modules.notifications.dispatch_job"]

        dynamic "env" {
          for_each = local.plain_env
          content {
            name  = env.key
            value = env.value
          }
        }

        dynamic "env" {
          for_each = local.secret_env
          content {
            name = env.key
            value_source {
              secret_key_ref {
                secret  = google_secret_manager_secret.app[env.value].secret_id
                version = "latest"
              }
            }
          }
        }
      }
    }
  }

  depends_on = [google_secret_manager_secret_iam_member.api_reads, google_secret_manager_secret_version.app]
}
