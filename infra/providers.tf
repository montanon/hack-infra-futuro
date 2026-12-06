provider "aws" {
  region = var.region

  default_tags {
    tags = {
      Project   = "hif"
      ManagedBy = "terraform"
    }
  }
}
