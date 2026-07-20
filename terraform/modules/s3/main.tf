resource "aws_s3_bucket" "raw" {
  bucket = "${var.project_name}-raw-${var.env}"
}

resource "aws_s3_bucket" "silver" {
  bucket = "${var.project_name}-silver-${var.env}"
}

resource "aws_s3_bucket" "gold" {
  bucket = "${var.project_name}-gold-${var.env}"
}

resource "aws_s3_bucket_versioning" "raw" {
  bucket = aws_s3_bucket.raw.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_public_access_block" "raw" {
  bucket                  = aws_s3_bucket.raw.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}