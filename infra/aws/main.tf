# Bedrock Knowledge Base on Amazon S3 Vectors (no always-on vector database), the policy
# sections as its S3 data source, and a monthly budget alert for the demo account.
#   make sections && terraform apply && aws bedrock-agent start-ingestion-job ...

terraform {
  required_version = ">= 1.10"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 6.0, < 7.0"
    }
  }
}

variable "name" {
  type    = string
  default = "harbor-rag"
}

variable "region" {
  type    = string
  default = "us-east-1"
}

variable "embedding_model" {
  description = "Bedrock embedding model; Titan Text Embeddings v2 returns 1024 dimensions."
  type        = string
  default     = "amazon.titan-embed-text-v2:0"
}

variable "monthly_budget_usd" {
  type    = number
  default = 15
}

variable "budget_email" {
  description = "Who is told at 80% of actual and 100% of forecast spend."
  type        = string
}

provider "aws" {
  region = var.region
  default_tags {
    tags = { project = "multicloud-rag", managed-by = "terraform" }
  }
}

data "aws_caller_identity" "current" {}

locals {
  sections      = "${path.module}/../../build/sections/aws"
  embedding_arn = "arn:aws:bedrock:${var.region}::foundation-model/${var.embedding_model}"
}

# The documents are a fictional, public demo corpus: access logs would only add a second
# bucket to tear down.
#trivy:ignore:AWS-0089
resource "aws_s3_bucket" "docs" {
  bucket_prefix = "${var.name}-docs-"
  force_destroy = true # demo content only; tear-down must not leave a bucket behind
}

resource "aws_s3_bucket_public_access_block" "docs" {
  bucket                  = aws_s3_bucket.docs.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_kms_key" "docs" {
  description             = "${var.name}: knowledge base documents"
  enable_key_rotation     = true
  deletion_window_in_days = 7
}

resource "aws_s3_bucket_server_side_encryption_configuration" "docs" {
  bucket = aws_s3_bucket.docs.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.docs.arn
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_versioning" "docs" {
  bucket = aws_s3_bucket.docs.id
  versioning_configuration {
    status = "Enabled"
  }
}

# One object per policy section, with a .metadata.json sidecar carrying its source_id,
# so a citation names the same section on every backend.
resource "aws_s3_object" "sections" {
  for_each = fileset(local.sections, "*")

  bucket = aws_s3_bucket.docs.id
  key    = "sections/${each.value}"
  source = "${local.sections}/${each.value}"
  etag   = filemd5("${local.sections}/${each.value}")
}

resource "aws_s3vectors_vector_bucket" "this" {
  vector_bucket_name = "${var.name}-vectors"
  force_destroy      = true
}

resource "aws_s3vectors_index" "this" {
  vector_bucket_name = aws_s3vectors_vector_bucket.this.vector_bucket_name
  index_name         = "policies"
  data_type          = "float32"
  dimension          = 1024
  distance_metric    = "cosine"

  metadata_configuration {
    # Bedrock stores chunk text and metadata here; they must not count as filterable.
    non_filterable_metadata_keys = ["AMAZON_BEDROCK_TEXT", "AMAZON_BEDROCK_METADATA"]
  }
}

resource "aws_iam_role" "knowledge_base" {
  name = "${var.name}-knowledge-base"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "bedrock.amazonaws.com" }
      Action    = "sts:AssumeRole"
      Condition = { StringEquals = { "aws:SourceAccount" = data.aws_caller_identity.current.account_id } }
    }]
  })
}

resource "aws_iam_role_policy" "knowledge_base" {
  name = "embed-read-and-index"
  role = aws_iam_role.knowledge_base.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = "bedrock:InvokeModel", Resource = local.embedding_arn },
      { Effect = "Allow", Action = "s3:ListBucket", Resource = aws_s3_bucket.docs.arn },
      { Effect = "Allow", Action = "s3:GetObject", Resource = "${aws_s3_bucket.docs.arn}/sections/*" },
      {
        Effect    = "Allow"
        Action    = "kms:Decrypt"
        Resource  = aws_kms_key.docs.arn
        Condition = { StringEquals = { "kms:ViaService" = "s3.${var.region}.amazonaws.com" } }
      },
      {
        Effect   = "Allow"
        Action   = ["s3vectors:PutVectors", "s3vectors:GetVectors", "s3vectors:DeleteVectors", "s3vectors:QueryVectors", "s3vectors:GetIndex"]
        Resource = aws_s3vectors_index.this.index_arn
      },
    ]
  })
}

resource "aws_bedrockagent_knowledge_base" "this" {
  name     = var.name
  role_arn = aws_iam_role.knowledge_base.arn

  knowledge_base_configuration {
    type = "VECTOR"
    vector_knowledge_base_configuration {
      embedding_model_arn = local.embedding_arn
    }
  }

  storage_configuration {
    type = "S3_VECTORS"
    s3_vectors_configuration {
      index_arn = aws_s3vectors_index.this.index_arn
    }
  }

  depends_on = [aws_iam_role_policy.knowledge_base]
}

resource "aws_bedrockagent_data_source" "sections" {
  knowledge_base_id = aws_bedrockagent_knowledge_base.this.id
  name              = "policy-sections"

  data_source_configuration {
    type = "S3"
    s3_configuration {
      bucket_arn         = aws_s3_bucket.docs.arn
      inclusion_prefixes = ["sections/"]
    }
  }

  # Sections are already one topic each; splitting them would break stable source IDs.
  vector_ingestion_configuration {
    chunking_configuration {
      chunking_strategy = "NONE"
    }
  }
}

resource "aws_budgets_budget" "demo" {
  name         = "${var.name}-monthly"
  budget_type  = "COST"
  limit_amount = tostring(var.monthly_budget_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.budget_email]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.budget_email]
  }
}

output "knowledge_base_id" {
  description = "RAG_BEDROCK_KNOWLEDGE_BASE_ID"
  value       = aws_bedrockagent_knowledge_base.this.id
}

output "ingest_command" {
  value = "aws bedrock-agent start-ingestion-job --knowledge-base-id ${aws_bedrockagent_knowledge_base.this.id} --data-source-id ${aws_bedrockagent_data_source.sections.data_source_id} --region ${var.region}"
}
