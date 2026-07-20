data "archive_file" "fred_extractor" {
  type        = "zip"
  source_dir  = "${path.root}/../../../lambda/fred_extractor"
  output_path = "${path.root}/../../../lambda/fred_extractor.zip"
}

resource "aws_lambda_function" "fred_extractor" {
  function_name    = "${var.project_name}-fred-extractor"
  role             = var.lambda_role_arn
  handler          = "handler.lambda_handler"
  runtime          = "python3.12"
  filename         = data.archive_file.fred_extractor.output_path
  source_code_hash = data.archive_file.fred_extractor.output_base64sha256
  timeout          = 60

  environment {
    variables = {
      RAW_BUCKET_NAME = var.raw_bucket_name
    }
  }
}
