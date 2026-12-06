output "state_bucket" {
  description = "Name of the S3 bucket that holds the Terraform state of the root module."
  value       = aws_s3_bucket.state.id
}

output "backend_hcl" {
  description = "Content of infra/backend.hcl. Write it with: terraform output -raw backend_hcl > ../backend.hcl"
  value       = "bucket = \"${aws_s3_bucket.state.id}\"\n"
}
