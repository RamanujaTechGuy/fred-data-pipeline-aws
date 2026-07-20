resource "aws_glue_catalog_database" "econ_db" {
  name = "${replace(var.project_name, "-", "_")}_db"
}

resource "aws_s3_object" "glue_script" {
  bucket = var.raw_bucket_name
  key    = "glue_scripts/fred_transform.py"
  source = "${path.root}/../../../glue_jobs/fred_transform.py"
  etag   = filemd5("${path.root}/../../../glue_jobs/fred_transform.py")
}

resource "aws_iam_role" "glue_role" {
  name = "${var.project_name}-glue-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "glue.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "glue_service" {
  role       = aws_iam_role.glue_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSGlueServiceRole"
}

resource "aws_iam_role_policy" "glue_s3_access" {
  name = "${var.project_name}-glue-s3-access"
  role = aws_iam_role.glue_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:ListBucket"]
        Resource = [var.raw_bucket_arn, "${var.raw_bucket_arn}/*"]
      },
      {
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:PutObject", "s3:ListBucket"]
        Resource = [var.silver_bucket_arn, "${var.silver_bucket_arn}/*"]
      }
    ]
  })
}

resource "aws_glue_job" "fred_transform" {
  name     = "${var.project_name}-fred-transform"
  role_arn = aws_iam_role.glue_role.arn

  command {
    name            = "glueetl"
    script_location = "s3://${var.raw_bucket_name}/glue_scripts/fred_transform.py"
    python_version  = "3"
  }

  default_arguments = {
    "--RAW_BUCKET"                       = var.raw_bucket_name
    "--SILVER_BUCKET"                    = var.silver_bucket_name
    "--job-language"                     = "python"
    "--TempDir"                          = "s3://${var.raw_bucket_name}/glue-temp/"
    "--enable-metrics"                   = "true"
    "--enable-continuous-cloudwatch-log" = "true"
  }

  glue_version      = "4.0"
  number_of_workers = 2
  worker_type       = "G.1X"
  timeout           = 10
}

resource "aws_glue_trigger" "daily_transform" {
  name     = "${var.project_name}-daily-fred-transform-trigger"
  type     = "SCHEDULED"
  schedule = "cron(0 7 * * ? *)" # 7 AM UTC - 1 hour after Lambda extraction

  actions {
    job_name = aws_glue_job.fred_transform.name
  }

  start_on_creation = true
}

resource "aws_glue_crawler" "silver_crawler" {
  name          = "${var.project_name}-silver-crawler"
  role          = aws_iam_role.glue_role.arn
  database_name = aws_glue_catalog_database.econ_db.name

  s3_target {
    path = "s3://${var.silver_bucket_name}/fred_observations/"
  }

  schema_change_policy {
    update_behavior = "UPDATE_IN_DATABASE"
    delete_behavior = "LOG"
  }
}
