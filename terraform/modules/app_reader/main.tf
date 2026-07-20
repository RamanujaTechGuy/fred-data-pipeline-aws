resource "aws_iam_user" "dashboard_reader" {
  name = "${var.project_name}-dashboard-reader"
}

resource "aws_iam_user_policy" "dashboard_permissions" {
  name = "${var.project_name}-dashboard-policy"
  user = aws_iam_user.dashboard_reader.name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "athena:StartQueryExecution",
          "athena:GetQueryExecution",
          "athena:GetQueryResults",
          "athena:StopQueryExecution"
        ]
        Resource = "*"
      },
      {
        Effect = "Allow"
        Action = [
          "glue:GetTable",
          "glue:GetDatabase",
          "glue:GetPartitions"
        ]
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:ListBucket", "s3:GetBucketLocation"]
        Resource = [var.silver_bucket_arn, "${var.silver_bucket_arn}/*"]
      },
      {
        Effect   = "Allow"
        Action   = ["s3:PutObject", "s3:GetObject", "s3:ListBucket"]
        Resource = [var.silver_bucket_arn, "${var.silver_bucket_arn}/athena-results/*"]
      }
    ]
  })
}
