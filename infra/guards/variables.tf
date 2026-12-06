variable "region" {
  description = "AWS region of the stack."
  type        = string
  default     = "us-east-1"
}

variable "project_tag" {
  description = "Value of the Project tag on every resource (provider default_tags)."
  type        = string
  default     = "hackathon-infra-futuro"
}

variable "project" {
  description = "The stack's name prefix (cluster, repositories, log groups)."
  type        = string
  default     = "hif"
}

variable "deploy_users" {
  description = "IAM users that deploy the stack; each gets the deny-delete policy. Pass them in a git-ignored *.auto.tfvars."
  type        = set(string)
}
