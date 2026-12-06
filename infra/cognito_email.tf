# A verified SES identity for the apex domain. With cognito_ses_email = true the pool (cognito.tf) moves to
# email_sending_account = DEVELOPER with this identity as source_arn and sends from local.cognito_email_from. DEVELOPER
# needs no SES sending authorization policy: Cognito sends through its service-linked role
# AWSServiceRoleForAmazonCognitoIdpEmailService, which it creates itself on the first switch with the applier's
# credentials (iam:CreateServiceLinkedRole). In the SES sandbox it only reaches verified recipients, so the variable
# stays false until production access is granted. See
# https://docs.aws.amazon.com/cognito/latest/developerguide/user-pool-email.html.
#
# The SES identity is the apex domain: its records (_amazonses and <token>._domainkey) do not touch Resend's records
# under notifications.<domain_name> (extra_dns_records.auto.tfvars).
locals {
  cognito_email_from = "Territoria <no-responder@${var.domain_name}>"
}

resource "aws_ses_domain_identity" "main" {
  domain = var.domain_name
}

resource "aws_route53_record" "ses_verification" {
  zone_id = aws_route53_zone.main.zone_id
  name    = "_amazonses.${var.domain_name}"
  type    = "TXT"
  ttl     = 600
  records = [aws_ses_domain_identity.main.verification_token]
}

resource "aws_ses_domain_dkim" "main" {
  domain = aws_ses_domain_identity.main.domain
}

resource "aws_route53_record" "ses_dkim" {
  count   = 3 # SES Easy DKIM always issues three tokens
  zone_id = aws_route53_zone.main.zone_id
  name    = "${aws_ses_domain_dkim.main.dkim_tokens[count.index]}._domainkey.${var.domain_name}"
  type    = "CNAME"
  ttl     = 600
  records = ["${aws_ses_domain_dkim.main.dkim_tokens[count.index]}.dkim.amazonses.com"]
}

# Waits (up to 45 minutes) until SES sees the TXT record, so the pool is never pointed at an unverified identity.
resource "aws_ses_domain_identity_verification" "main" {
  domain     = aws_ses_domain_identity.main.id
  depends_on = [aws_route53_record.ses_verification]
}
