output "glue_job_name" {
  value = aws_glue_job.fred_transform.name
}

output "glue_database_name" {
  value = aws_glue_catalog_database.econ_db.name
}
