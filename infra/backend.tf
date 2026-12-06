# State lives in the S3 bucket created by ./bootstrap. A backend block cannot use variables or data
# sources, so the bucket name (it contains the account id) is passed at init time:
#   terraform init -backend-config=backend.hcl
# (copy backend.hcl.example to backend.hcl, which is git-ignored). Locking uses an S3 lock file
# (use_lockfile), so no DynamoDB table is needed.
terraform {
  backend "s3" {
    key          = "hif/terraform.tfstate"
    region       = "us-east-1"
    encrypt      = true
    use_lockfile = true
  }
}
