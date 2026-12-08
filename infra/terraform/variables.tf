variable "project_id" {
  description = "The GCP project for this environment (one project per environment)."
  type        = string
}

variable "region" {
  description = "Mumbai. Data for Indian users stays in India."
  type        = string
  default     = "asia-south1"
}

variable "env_name" {
  description = "staging or production. Used in resource names."
  type        = string
  validation {
    condition     = contains(["staging", "production"], var.env_name)
    error_message = "env_name must be staging or production."
  }
}

variable "domain" {
  description = "The public host name (for example app.example.in). Needed for the HTTPS certificate: the app's __Host- cookies only work over HTTPS. Point an A record at the load balancer address (output lb_ip)."
  type        = string
}

variable "api_image" {
  description = "Full API image, with a tag or digest (the output of backend/Dockerfile), in this environment's Artifact Registry."
  type        = string
}

variable "web_image" {
  description = "Full web image, with a tag or digest (the output of frontend/Dockerfile built with NEXT_PUBLIC_API_MODE=live)."
  type        = string
}

variable "app_env" {
  description = <<-EOT
    BALKADU_ENV for the API. "production" refuses to start until a real SMS provider, a real email provider and an
    approved consent method exist (see backend/balkadu/platform/config.py), so it cannot run yet. Staging uses
    "development": synthetic data only, one-time codes are written to the log instead of being sent.
  EOT
  type        = string
  default     = "production"
  validation {
    condition     = contains(["development", "production"], var.app_env)
    error_message = "app_env must be development or production."
  }
}

variable "ai_models" {
  description = "Tier alias to model ID (BALKADU_AI_MODELS). Production needs it set explicitly; the IDs come from the evals."
  type        = map(string)
  default     = { flash = "gemini-2.5-flash", flash_lite = "gemini-2.5-flash-lite" }
}

variable "ai_provider" {
  description = "fake (offline) or vertex_gemini (the service account's identity; no API key)."
  type        = string
  default     = "vertex_gemini"
  validation {
    condition     = contains(["fake", "vertex_gemini"], var.ai_provider)
    error_message = "ai_provider must be fake or vertex_gemini (gemini_api is for local development only)."
  }
}

variable "admin_api_enabled" {
  description = "Turn on the staff API. Keep it off until staff sign-in has a second factor or sits behind IAP."
  type        = bool
  default     = false
}

# ---- sizing ----------------------------------------------------------------------------------
variable "db_tier" {
  description = "Cloud SQL machine type. Pilot: db-custom-1-3840. Staging can use db-f1-micro."
  type        = string
  default     = "db-custom-1-3840"
}

variable "db_disk_gb" {
  type    = number
  default = 20
}

variable "db_high_availability" {
  description = "Regional (two-zone) database. Switch on when paying schools start."
  type        = bool
  default     = false
}

variable "redis_memory_gb" {
  type    = number
  default = 1
}

variable "api_min_instances" {
  description = "1 in production during pilot hours; 0 for staging (scales to zero)."
  type        = number
  default     = 0
}

variable "api_max_instances" {
  type    = number
  default = 5
}

variable "web_min_instances" {
  type    = number
  default = 0
}

variable "web_max_instances" {
  type    = number
  default = 5
}

variable "deletion_protection" {
  description = "Stops Terraform from deleting the database and the Cloud Run services. Keep true in production."
  type        = bool
  default     = true
}

# ---- operations --------------------------------------------------------------------------------
variable "nightly_schedule" {
  description = "Cron (in Asia/Kolkata time) for the nightly job: due deletions, retention, reminders, weekly reports."
  type        = string
  default     = "30 2 * * *"
}

variable "dispatch_schedule" {
  description = "Cron (in Asia/Kolkata time) for the job that sends queued parent alerts between nightly runs."
  type        = string
  default     = "*/10 * * * *"
}

variable "alert_email" {
  description = "Where alerts go. Add a phone push or SMS channel in the console for the P1 alerts."
  type        = string
}
