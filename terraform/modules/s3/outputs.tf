output "raw_bucket_name" {
  value = aws_s3_bucket.raw.bucket
}

output "silver_bucket_name" {
  value = aws_s3_bucket.silver.bucket
}

output "gold_bucket_name" {
  value = aws_s3_bucket.gold.bucket
}

output "raw_bucket_arn" {
  value = aws_s3_bucket.raw.arn
}
output "silver_bucket_arn" {
  value = aws_s3_bucket.silver.arn
}
