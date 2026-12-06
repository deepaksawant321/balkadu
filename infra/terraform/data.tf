# ---- PostgreSQL 16 with pgvector ---------------------------------------------------------------
resource "random_password" "db" {
  length  = 40
  special = false # goes into a URL
}

resource "google_sql_database_instance" "main" {
  name                = local.prefix
  region              = var.region
  database_version    = "POSTGRES_16"
  deletion_protection = var.deletion_protection

  settings {
    tier              = var.db_tier
    edition           = "ENTERPRISE"
    availability_type = var.db_high_availability ? "REGIONAL" : "ZONAL"
    disk_type         = "PD_SSD"
    disk_size         = var.db_disk_gb
    disk_autoresize   = true

    ip_configuration {
      ipv4_enabled    = false
      private_network = google_compute_network.main.id
      ssl_mode        = "ENCRYPTED_ONLY"
    }

    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true
      start_time                     = "21:00" # UTC, 02:30 in India
      transaction_log_retention_days = 7
      backup_retention_settings {
        retained_backups = 30
      }
    }

    maintenance_window {
      day  = 7 # Sunday
      hour = 21
    }

    insights_config {
      query_insights_enabled = true
    }
  }

  depends_on = [google_service_networking_connection.private_services]
}

resource "google_sql_database" "app" {
  name     = "balkadu"
  instance = google_sql_database_instance.main.name
}

# Created through the Cloud SQL API, so it may create the extensions the first migration needs
# (vector, pg_trgm, citext). A separate, narrower role for the running API is a later hardening step.
resource "google_sql_user" "app" {
  name     = "balkadu"
  instance = google_sql_database_instance.main.name
  password = random_password.db.result
}

# ---- Redis (cache, rate limits, quotas, one-time codes) ----------------------------------------
resource "google_redis_instance" "main" {
  name               = local.prefix
  region             = var.region
  tier               = "BASIC"
  memory_size_gb     = var.redis_memory_gb
  redis_version      = "REDIS_7_0"
  authorized_network = google_compute_network.main.id
  connect_mode       = "DIRECT_PEERING"
  auth_enabled       = true

  depends_on = [google_project_service.apis]
}
