output "lambda_function_name" {
  value = aws_lambda_function.fred_extractor.function_name
}

output "lambda_function_arn" {
  value = aws_lambda_function.fred_extractor.arn
}
