# Alerts from SYSTEM_ARCHITECTURE §10.2 that can be made from platform metrics. The ones that need app
# metrics (queue age, AI error rate and cost, safety-case SLA) wait for the app to export them.

resource "google_monitoring_notification_channel" "email" {
  display_name = "${local.prefix} alerts"
  type         = "email"
  labels = {
    email_address = var.alert_email
  }
  depends_on = [google_project_service.apis]
}

locals {
  channels = [google_monitoring_notification_channel.email.id]
}

resource "google_monitoring_uptime_check_config" "health" {
  display_name = "${local.prefix} /api/health"
  timeout      = "10s"
  period       = "60s"

  http_check {
    path         = "/api/health"
    port         = 443
    use_ssl      = true
    validate_ssl = true
  }

  monitored_resource {
    type = "uptime_url"
    labels = {
      project_id = var.project_id
      host       = var.domain
    }
  }

  depends_on = [google_project_service.apis]
}

resource "google_monitoring_alert_policy" "uptime" {
  display_name          = "${local.prefix}: the site is not answering"
  combiner              = "OR"
  notification_channels = local.channels

  conditions {
    display_name = "Health check failing"
    condition_threshold {
      filter          = "metric.type=\"monitoring.googleapis.com/uptime_check/check_passed\" AND metric.label.check_id=\"${google_monitoring_uptime_check_config.health.uptime_check_id}\" AND resource.type=\"uptime_url\""
      comparison      = "COMPARISON_GT"
      threshold_value = 1
      duration        = "60s"
      aggregations {
        alignment_period     = "1200s"
        per_series_aligner   = "ALIGN_NEXT_OLDER"
        cross_series_reducer = "REDUCE_COUNT_FALSE"
        group_by_fields      = ["resource.*"]
      }
    }
  }
}

resource "google_monitoring_alert_policy" "api_5xx" {
  display_name          = "${local.prefix}: API errors above 2% for 5 minutes"
  combiner              = "OR"
  notification_channels = local.channels

  conditions {
    display_name = "5xx share of requests"
    condition_threshold {
      filter             = "metric.type=\"run.googleapis.com/request_count\" AND resource.type=\"cloud_run_revision\" AND resource.label.service_name=\"${google_cloud_run_v2_service.api.name}\" AND metric.label.response_code_class=\"5xx\""
      denominator_filter = "metric.type=\"run.googleapis.com/request_count\" AND resource.type=\"cloud_run_revision\" AND resource.label.service_name=\"${google_cloud_run_v2_service.api.name}\""
      comparison         = "COMPARISON_GT"
      threshold_value    = 0.02
      duration           = "300s"
      aggregations {
        alignment_period     = "60s"
        per_series_aligner   = "ALIGN_RATE"
        cross_series_reducer = "REDUCE_SUM"
      }
      denominator_aggregations {
        alignment_period     = "60s"
        per_series_aligner   = "ALIGN_RATE"
        cross_series_reducer = "REDUCE_SUM"
      }
    }
  }
}

resource "google_monitoring_alert_policy" "database_cpu" {
  display_name          = "${local.prefix}: database CPU above 80%"
  combiner              = "OR"
  notification_channels = local.channels

  conditions {
    display_name = "Cloud SQL CPU"
    condition_threshold {
      filter          = "metric.type=\"cloudsql.googleapis.com/database/cpu/utilization\" AND resource.type=\"cloudsql_database\" AND resource.label.database_id=\"${var.project_id}:${google_sql_database_instance.main.name}\""
      comparison      = "COMPARISON_GT"
      threshold_value = 0.8
      duration        = "600s"
      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_MEAN"
      }
    }
  }
}

# The nightly job. "No log in 26 hours" can't be written as an alert (Cloud Monitoring limits "absent" to
# 23.5 hours, which would fire every day for a job that runs every 24), so the two ways it can go wrong are
# watched directly: it ran and failed, or the scheduler could not start it.
resource "google_monitoring_alert_policy" "nightly_failed" {
  display_name          = "${local.prefix}: the nightly job failed"
  combiner              = "OR"
  notification_channels = local.channels

  conditions {
    display_name = "Failed execution"
    condition_threshold {
      filter          = "metric.type=\"run.googleapis.com/job/completed_execution_count\" AND resource.type=\"cloud_run_job\" AND resource.label.job_name=\"${google_cloud_run_v2_job.maintenance.name}\" AND metric.label.result=\"failed\""
      comparison      = "COMPARISON_GT"
      threshold_value = 0
      duration        = "0s"
      aggregations {
        alignment_period   = "3600s"
        per_series_aligner = "ALIGN_DELTA"
      }
    }
  }
}

resource "google_monitoring_alert_policy" "scheduler_failed" {
  display_name          = "${local.prefix}: the scheduler could not start the nightly job"
  combiner              = "OR"
  notification_channels = local.channels

  conditions {
    display_name = "Scheduler error"
    condition_matched_log {
      filter = "resource.type=\"cloud_scheduler_job\" AND resource.labels.job_id=\"${google_cloud_scheduler_job.nightly.name}\" AND severity>=ERROR"
    }
  }

  alert_strategy {
    notification_rate_limit {
      period = "3600s"
    }
  }
}

# A parent alert that used its last attempt is never sent: someone has to look. A single failed send is
# retried by the next run and is not an alarm, so the job only exits non-zero when a message gave up.
resource "google_monitoring_alert_policy" "dispatch_gave_up" {
  display_name          = "${local.prefix}: a parent alert could not be sent"
  combiner              = "OR"
  notification_channels = local.channels

  conditions {
    display_name = "Dispatch job failed"
    condition_threshold {
      filter          = "metric.type=\"run.googleapis.com/job/completed_execution_count\" AND resource.type=\"cloud_run_job\" AND resource.label.job_name=\"${google_cloud_run_v2_job.dispatch.name}\" AND metric.label.result=\"failed\""
      comparison      = "COMPARISON_GT"
      threshold_value = 0
      duration        = "0s"
      aggregations {
        alignment_period   = "3600s"
        per_series_aligner = "ALIGN_DELTA"
      }
    }
  }
}

resource "google_monitoring_alert_policy" "dispatch_scheduler_failed" {
  display_name          = "${local.prefix}: the scheduler could not start the alert dispatch"
  combiner              = "OR"
  notification_channels = local.channels

  conditions {
    display_name = "Scheduler error"
    condition_matched_log {
      filter = "resource.type=\"cloud_scheduler_job\" AND resource.labels.job_id=\"${google_cloud_scheduler_job.dispatch.name}\" AND severity>=ERROR"
    }
  }

  alert_strategy {
    notification_rate_limit {
      period = "3600s"
    }
  }
}
