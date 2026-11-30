# Vertex AI RAG Engine corpus over the policy sections, and a billing budget.
# RagManagedDb is backed by provisioned capacity that bills while it exists, so this
# stack is for demo runs: apply, ingest, evaluate, then set rag_db_tier = "unprovisioned"
# and destroy (docs/adr/0004).

terraform {
  required_version = ">= 1.10"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 8.0, < 9.0"
    }
  }
}

variable "project_id" {
  type = string
}

variable "region" {
  type    = string
  default = "europe-west4"
}

variable "rag_db_tier" {
  description = "basic for a demo run; unprovisioned releases the managed database (and its data)."
  type        = string
  default     = "basic"

  validation {
    condition     = contains(["basic", "unprovisioned"], var.rag_db_tier)
    error_message = "Use basic for a demo or unprovisioned to release it; scaled is not for a demo budget."
  }
}

variable "billing_account" {
  description = "Billing account ID for the budget alert."
  type        = string
}

variable "monthly_budget_usd" {
  type    = number
  default = 15
}

provider "google" {
  project = var.project_id
  region  = var.region
}

data "google_project" "this" {}

locals {
  sections = "${path.module}/../../build/sections/vertex"
}

# Google-managed encryption is enough for a fictional, public demo corpus; a CMEK key
# would outlive the demo (keys cannot be deleted, only their versions destroyed).
#trivy:ignore:GCP-0066
resource "google_storage_bucket" "docs" {
  name                        = "${var.project_id}-harbor-rag-docs"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true
  versioning {
    enabled = true
  }
}

resource "google_storage_bucket_object" "sections" {
  for_each = fileset(local.sections, "*.txt")

  bucket = google_storage_bucket.docs.name
  name   = "sections/${each.value}"
  source = "${local.sections}/${each.value}"
}

resource "google_vertex_ai_rag_engine_config" "this" {
  region = var.region
  rag_managed_db_config {
    dynamic "basic" {
      for_each = var.rag_db_tier == "basic" ? [1] : []
      content {}
    }
    dynamic "unprovisioned" {
      for_each = var.rag_db_tier == "unprovisioned" ? [1] : []
      content {}
    }
  }
}

resource "google_vertex_ai_rag_corpus" "policies" {
  count = var.rag_db_tier == "basic" ? 1 : 0

  display_name = "harbor-policies"
  region       = var.region

  vector_db_config {
    rag_managed_db {
      knn {}
    }
    rag_embedding_model_config {
      vertex_prediction_endpoint {
        endpoint = "projects/${var.project_id}/locations/${var.region}/publishers/google/models/text-embedding-005"
      }
    }
  }

  depends_on = [google_vertex_ai_rag_engine_config.this]
}

resource "google_vertex_ai_rag_file" "sections" {
  for_each = var.rag_db_tier == "basic" ? google_storage_bucket_object.sections : {}

  rag_corpus = google_vertex_ai_rag_corpus.policies[0].name
  region     = var.region

  gcs_source {
    uris = ["gs://${google_storage_bucket.docs.name}/${each.value.name}"]
  }

  # Sections are short; one chunk each keeps the header line with its text.
  rag_file_transformation_config {
    rag_file_chunking_config {
      fixed_length_chunking {
        chunk_size    = 1024
        chunk_overlap = 0
      }
    }
  }
}

resource "google_billing_budget" "demo" {
  billing_account = var.billing_account
  display_name    = "harbor-rag monthly"

  budget_filter {
    projects = ["projects/${data.google_project.this.number}"]
  }

  amount {
    specified_amount {
      currency_code = "USD"
      units         = tostring(var.monthly_budget_usd)
    }
  }

  threshold_rules {
    threshold_percent = 0.8
  }
  threshold_rules {
    threshold_percent = 1.0
    spend_basis       = "FORECASTED_SPEND"
  }
}

output "rag_corpus" {
  description = "RAG_VERTEX_RAG_CORPUS"
  value       = try(google_vertex_ai_rag_corpus.policies[0].name, null)
}
