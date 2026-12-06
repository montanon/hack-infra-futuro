# Cognito's own mails (invitation, verification code, forgot password) come from an address on our domain instead of
# no-reply@verificationemail.com. The pool keeps email_sending_account = COGNITO_DEFAULT: Cognito sends through its
# own SES, so our account's SES sandbox does not apply (any recipient, no 96 h production-access review), and the
# daily limit stays Cognito's. DEVELOPER (our SES) would lift that limit but, in the sandbox, only reach verified
# recipients. See https://docs.aws.amazon.com/cognito/latest/developerguide/user-pool-email.html.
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

# Sending authorization: Cognito may send from this identity only on behalf of a user pool in this account. The
# condition names the account's pools with a wildcard because the pool's own ARN would make a cycle (the pool's
# email_configuration points at this policy).
resource "aws_ses_identity_policy" "cognito" {
  identity = aws_ses_domain_identity_verification.main.arn
  name     = "cognito-user-pool"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "CognitoSendsAccountMail"
      Effect    = "Allow"
      Principal = { Service = "email.cognito-idp.amazonaws.com" }
      Action    = ["ses:SendEmail", "ses:SendRawEmail"]
      Resource  = aws_ses_domain_identity_verification.main.arn
      Condition = {
        StringEquals = { "aws:SourceAccount" = data.aws_caller_identity.current.account_id }
        ArnLike      = { "aws:SourceArn" = "arn:aws:cognito-idp:${var.region}:${data.aws_caller_identity.current.account_id}:userpool/*" }
      }
    }]
  })
}
