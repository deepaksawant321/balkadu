# Each key has one purpose, is at least 32 characters, and all differ (the API refuses to start otherwise).
# The values are made here and kept in Secret Manager; they are also in the Terraform state, so the state
# bucket must be locked down (see README). Rotate by adding a version; for REF_KEYS add a version and
# never remove one that stored references still use.

resource "random_password" "otp_pepper" {
  length  = 48
  special = false
}

resource "random_password" "hash_key" {
  length  = 48
  special = false
}

resource "random_password" "ref_key_v1" {
  length  = 48
  special = false
}

locals {
  # The names are fixed text on purpose: for_each cannot loop over a map whose values are secret.
  secret_names = toset(["otp-pepper", "hash-key", "ref-keys", "database-url", "redis-url"])

  secret_values = {
    "otp-pepper"   = random_password.otp_pepper.result
    "hash-key"     = random_password.hash_key.result
    "ref-keys"     = jsonencode({ "1" = random_password.ref_key_v1.result })
    "database-url" = "postgresql+psycopg://${google_sql_user.app.name}:${random_password.db.result}@${google_sql_database_instance.main.private_ip_address}:5432/${google_sql_database.app.name}?sslmode=require"
    "redis-url"    = "redis://:${google_redis_instance.main.auth_string}@${google_redis_instance.main.host}:${google_redis_instance.main.port}/0"
  }
}

resource "google_secret_manager_secret" "app" {
  for_each  = local.secret_names
  secret_id = "${local.prefix}-${each.key}"

  replication {
    user_managed {
      replicas {
        location = var.region
      }
    }
  }

  depends_on = [google_project_service.apis]
}

resource "google_secret_manager_secret_version" "app" {
  for_each    = local.secret_names
  secret      = google_secret_manager_secret.app[each.key].id
  secret_data = local.secret_values[each.key]
}

resource "google_secret_manager_secret_iam_member" "api_reads" {
  for_each  = local.secret_names
  secret_id = google_secret_manager_secret.app[each.key].id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.api.email}"
}
