# A verified SES identity for the apex domain, kept for later: the pool stays on email_sending_account =
# COGNITO_DEFAULT (cognito.tf), which sends from no-reply@verificationemail.com and rejects a custom From address.
# Pointing the pool at this identity needs DEVELOPER (our SES), which in the sandbox only reaches verified recipients
# until production access is granted. See https://docs.aws.amazon.com/cognito/latest/developerguide/user-pool-email.html.
#
# The SES identity is the apex domain: its records (_amazonses and <token>._domainkey) do not touch Resend's records
# under notifications.<domain_name> (extra_dns_records.auto.tfvars).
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

# Waits (up to 45 minutes) until SES sees the TXT record, so the identity is ready once the pool moves to DEVELOPER.
resource "aws_ses_domain_identity_verification" "main" {
  domain     = aws_ses_domain_identity.main.id
  depends_on = [aws_route53_record.ses_verification]
}
