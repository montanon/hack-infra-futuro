variable "region" {
  description = "AWS region for the state bucket."
  type        = string
  default     = "us-east-1"
}

variable "project" {
  description = "Prefix for every resource name. The state bucket is named <project>-tfstate-<account id>."
  type        = string
  default     = "hif"
}
