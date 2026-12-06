variable "region" {
  description = "AWS region for the state bucket."
  type        = string
  default     = "us-east-1"
}

variable "project_tag" {
  description = "Value of the Project tag on every resource the bootstrap creates (provider default_tags). Filter by it in the AWS console and Cost Explorer."
  type        = string
  default     = "hackathon-infra-futuro"
}
variable "project" {
  description = "Prefix for every resource name. The state bucket is named <project>-tfstate-<account id>."
  type        = string
  default     = "hif"
}
