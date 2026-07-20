terraform {
    backend "s3" {
        bucket = "econ-pipeline-tfstate-ramk"
        key = "dev/terraform.tfstate"
        region = "us-east-1"
        dynamodb_table = "terraform-locks"
        encrypt = true
    }

}