terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.4"
    }
  }
}

provider "aws" {
  region = "us-east-1"
}

module "s3" {
  source       = "../../modules/s3"
  project_name = "econ-data-pipeline-ramk"
}

module "iam" {
  source         = "../../modules/iam"
  project_name   = "econ-data-pipeline-ramk"
  raw_bucket_arn = module.s3.raw_bucket_arn
}

module "lambda" {
  source          = "../../modules/lambda"
  project_name    = "econ-data-pipeline-ramk"
  lambda_role_arn = module.iam.lambda_role_arn
  raw_bucket_name = module.s3.raw_bucket_name
}


module "sns" {
  source       = "../../modules/sns"
  project_name = "econ-data-pipeline-ramk"
  alert_email  = "ramanujauta@gmail.com"
}

module "eventbridge" {
  source               = "../../modules/eventbridge"
  project_name         = "econ-data-pipeline-ramk"
  lambda_function_arn  = module.lambda.lambda_function_arn
  lambda_function_name = module.lambda.lambda_function_name
  sns_topic_arn        = module.sns.topic_arn
}

module "glue" {
  source             = "../../modules/glue"
  project_name       = "econ-data-pipeline-ramk"
  raw_bucket_name    = module.s3.raw_bucket_name
  raw_bucket_arn     = module.s3.raw_bucket_arn
  silver_bucket_name = module.s3.silver_bucket_name
  silver_bucket_arn  = module.s3.silver_bucket_arn
}


module "app_reader" {
  source            = "../../modules/app_reader"
  project_name      = "econ-data-pipeline-ramk"
  silver_bucket_arn = module.s3.silver_bucket_arn
}
