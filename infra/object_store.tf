# Production object store for the documents (ADR-0027, HIF-104): one private S3 bucket. The code
# (packages/documents/hif_documents/settings.py) reads OBJECT_STORE_KIND=s3, S3_BUCKET and S3_REGION, all required,
# and takes its credentials from the default boto3 chain, which on ECS is the task role. S3_ENDPOINT_URL stays unset.
locals {
  documents_bucket = "${local.name}-documents-${data.aws_caller_identity.current.account_id}" # S3 names are global

  object_store_env = [
    { name = "OBJECT_STORE_KIND", value = "s3" },
    { name = "S3_BUCKET", value = aws_s3_bucket.documents.id },
    { name = "S3_REGION", value = var.region },
  ]
}

resource "aws_s3_bucket" "documents" {
  bucket = local.documents_bucket
  # The bytes of every document live here and cannot be rebuilt from the database.
  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_s3_bucket_ownership_controls" "documents" {
  bucket = aws_s3_bucket.documents.id
  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_s3_bucket_public_access_block" "documents" {
  bucket                  = aws_s3_bucket.documents.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "documents" {
  bucket = aws_s3_bucket.documents.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
    bucket_key_enabled = true
  }
}

data "aws_iam_policy_document" "documents_bucket" {
  statement {
    sid       = "DenyInsecureTransport"
    effect    = "Deny"
    actions   = ["s3:*"]
    resources = [aws_s3_bucket.documents.arn, "${aws_s3_bucket.documents.arn}/*"]
    principals {
      type        = "*"
      identifiers = ["*"]
    }
    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }
}

resource "aws_s3_bucket_policy" "documents" {
  bucket     = aws_s3_bucket.documents.id
  policy     = data.aws_iam_policy_document.documents_bucket.json
  depends_on = [aws_s3_bucket_public_access_block.documents]
}

# Keys are content-addressed (blobs/sha256/..), so no versioning; failed multipart uploads would only cost storage.
resource "aws_s3_bucket_lifecycle_configuration" "documents" {
  bucket = aws_s3_bucket.documents.id
  rule {
    id     = "abort-incomplete-multipart-uploads"
    status = "Enabled"
    filter {}
    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }
}

# What S3ObjectStore does: put (multipart for large files), head, get, delete (a blob whose hash does not match is
# removed) and presigned GET URLs (signed with the same role). s3:ListBucket is what makes a missing key answer 404
# instead of 403 on head_object.
data "aws_iam_policy_document" "task_documents" {
  statement {
    sid       = "ListBucket"
    actions   = ["s3:ListBucket", "s3:ListBucketMultipartUploads"]
    resources = [aws_s3_bucket.documents.arn]
  }
  statement {
    sid = "ReadWriteObjects"
    actions = [
      "s3:GetObject",
      "s3:PutObject",
      "s3:DeleteObject",
      "s3:AbortMultipartUpload",
      "s3:ListMultipartUploadParts",
    ]
    resources = ["${aws_s3_bucket.documents.arn}/*"]
  }
}

resource "aws_iam_role_policy" "task_app_documents" {
  name   = "documents-bucket"
  role   = aws_iam_role.task_app.id
  policy = data.aws_iam_policy_document.task_documents.json
}
