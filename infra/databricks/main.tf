# Mosaic AI Vector Search over the policy sections, with Databricks-managed embeddings.
# Load the source table first (load_sections.sql). On Databricks Free Edition this
# costs nothing; on a paid workspace a Vector Search endpoint bills while it exists, so
# destroy it after a demo run (docs/adr/0004).

terraform {
  required_version = ">= 1.10"
  required_providers {
    databricks = {
      source  = "databricks/databricks"
      version = ">= 1.80, < 2.0"
    }
  }
}

variable "source_table" {
  description = "Delta table with source_id, title, text and uri, change data feed enabled."
  type        = string
  default     = "workspace.harbor_rag.policy_sections"
}

variable "embedding_endpoint" {
  type    = string
  default = "databricks-gte-large-en"
}

provider "databricks" {}

resource "databricks_vector_search_endpoint" "this" {
  name          = "harbor-rag"
  endpoint_type = "STANDARD"
}

resource "databricks_vector_search_index" "sections" {
  name          = "${var.source_table}_index"
  endpoint_name = databricks_vector_search_endpoint.this.name
  primary_key   = "source_id"
  index_type    = "DELTA_SYNC"

  delta_sync_index_spec {
    source_table  = var.source_table
    pipeline_type = "TRIGGERED"
    embedding_source_columns {
      name                          = "text"
      embedding_model_endpoint_name = var.embedding_endpoint
    }
  }
}

output "settings" {
  description = "RAG_DATABRICKS_VS_ENDPOINT and RAG_DATABRICKS_VS_INDEX"
  value       = { endpoint = databricks_vector_search_endpoint.this.name, index = databricks_vector_search_index.sections.name }
}
