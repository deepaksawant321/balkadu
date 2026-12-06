terraform {
  required_version = ">= 1.6"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  # State lives in a versioned GCS bucket created by hand once (see README). One prefix per environment:
  #   terraform init -backend-config="bucket=<state bucket>" -backend-config="prefix=balkadu/staging"
  backend "gcs" {}
}

provider "google" {
  project = var.project_id
  region  = var.region
}
