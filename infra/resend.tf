# E-mail goes through Resend (Cognito only does OAuth). The API key never appears in the repository: Terraform
# creates the secret with a placeholder and ignores later changes, so the real key is set once by hand:
#   aws secretsmanager put-secret-value --secret-id hif/resend-api-key --secret-string '<key>'
# and the api service picks it up on its next deployment (scripts/deploy.sh).
resource "aws_secretsmanager_secret" "resend" {
  name                    = "${local.name}/resend-api-key"
  description             = "Resend API key (set by hand)"
  recovery_window_in_days = var.secret_recovery_window_days
}

resource "aws_secretsmanager_secret_version" "resend" {
  secret_id     = aws_secretsmanager_secret.resend.id
  secret_string = "not-set-yet"
  lifecycle {
    ignore_changes = [secret_string]
  }
}

locals {
  resend_secret = [
    { name = var.resend_env_name, valueFrom = aws_secretsmanager_secret.resend.arn },
  ]
}

# Resend asks for DNS records (SPF, DKIM, MX) to verify the sending domain; put them in var.extra_dns_records.
resource "aws_route53_record" "extra" {
  for_each = { for r in var.extra_dns_records : "${r.name}|${r.type}" => r }
  zone_id  = aws_route53_zone.main.zone_id
  name     = each.value.name == "" ? var.domain_name : "${each.value.name}.${var.domain_name}"
  type     = each.value.type
  ttl      = each.value.ttl
  records  = each.value.records
}
