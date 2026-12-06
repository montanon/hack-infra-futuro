# Sign-in (ADR-0029): one Cognito user pool, people sign in with their e-mail through the managed login pages,
# and the web app is a public client using the authorization code grant with PKCE (no client secret). The API
# verifies the access tokens; it gets the pool's coordinates as plain env vars (none of them is secret).


locals {
  # Cognito redirects back to the app's root after sign-in and sign-out (apps/platform/web/src/api/cognito.ts).
  auth_redirect_urls = concat([for host in values(local.app_hosts) : "https://${host}/"], var.cognito_local_redirect_urls)

  # Sign-in lives on our own domain (auth.<domain_name>), not on amazoncognito.com.
  auth_host   = "${var.auth_subdomain}.${var.domain_name}"
  auth_domain = aws_cognito_user_pool_domain.main.domain

  # Env vars of every api container (platform_api.settings: PLATFORM_AUTH_MODE, PLATFORM_COGNITO_*).
  auth_env = [
    { name = "PLATFORM_AUTH_MODE", value = "cognito" },
    { name = "PLATFORM_COGNITO_REGION", value = var.region },
    { name = "PLATFORM_COGNITO_USER_POOL_ID", value = aws_cognito_user_pool.main.id },
    { name = "PLATFORM_COGNITO_CLIENT_ID", value = aws_cognito_user_pool_client.web.id },
    { name = "PLATFORM_COGNITO_DOMAIN", value = local.auth_domain },
  ]
}

resource "aws_cognito_user_pool" "main" {
  name = "${local.name}-users"

  # The e-mail is the sign-in name; Cognito sends a code to verify it.
  username_attributes      = ["email"]
  auto_verified_attributes = ["email"]
  username_configuration {
    case_sensitive = false
  }

  schema {
    name                = "email"
    attribute_data_type = "String"
    required            = true
    mutable             = true
    string_attribute_constraints {
      min_length = 5
      max_length = 254
    }
  }

  password_policy {
    minimum_length                   = 12
    require_lowercase                = true
    require_uppercase                = true
    require_numbers                  = true
    require_symbols                  = false
    temporary_password_validity_days = 7
  }

  admin_create_user_config {
    allow_admin_create_user_only = !var.cognito_self_signup
    invite_message_template {
      email_subject = "Tu acceso a Territoria"
      email_message = "Hola. Tu usuario es {username} y tu contraseña temporal es {####}. Al entrar te pediremos una nueva."
      sms_message   = "Usuario {username}, contraseña temporal {####}"
    }
  }

  verification_message_template {
    default_email_option = "CONFIRM_WITH_CODE"
    email_subject        = "Tu código de Territoria"
    email_message        = "Tu código de verificación es {####}"
  }

  account_recovery_setting {
    recovery_mechanism {
      name     = "verified_email"
      priority = 1
    }
  }

  # Off (cognito_ses_email = false): Cognito's own sender, no-reply@verificationemail.com (no SES sandbox, small daily
  # quota); COGNITO_DEFAULT rejects a custom From ("Cannot configure From email address for default email
  # configuration"). On: DEVELOPER, our SES sends from the verified domain identity (cognito_email.tf), which in the
  # SES sandbox reaches only verified recipients, so flip it only once SES production access is granted.
  email_configuration {
    email_sending_account = var.cognito_ses_email ? "DEVELOPER" : "COGNITO_DEFAULT"
    source_arn            = var.cognito_ses_email ? aws_ses_domain_identity_verification.main.arn : null
    from_email_address    = var.cognito_ses_email ? local.cognito_email_from : null
  }

  # Deleting the pool deletes every account.
  deletion_protection = var.cognito_deletion_protection ? "ACTIVE" : "INACTIVE"
}

resource "aws_cognito_user_pool_client" "web" {
  name         = "${local.name}-web"
  user_pool_id = aws_cognito_user_pool.main.id

  # A browser app cannot keep a secret: PKCE protects the code instead.
  generate_secret                      = false
  allowed_oauth_flows_user_pool_client = true
  allowed_oauth_flows                  = ["code"]
  allowed_oauth_scopes                 = ["openid", "email", "profile"]
  supported_identity_providers         = ["COGNITO"]
  callback_urls                        = local.auth_redirect_urls
  logout_urls                          = local.auth_redirect_urls
  explicit_auth_flows                  = ["ALLOW_USER_SRP_AUTH", "ALLOW_REFRESH_TOKEN_AUTH"]

  prevent_user_existence_errors = "ENABLED"
  enable_token_revocation       = true

  access_token_validity  = 60
  id_token_validity      = 60
  refresh_token_validity = 30
  token_validity_units {
    access_token  = "minutes"
    id_token      = "minutes"
    refresh_token = "days"
  }
}

resource "aws_cognito_user_pool_domain" "main" {
  domain                = local.auth_host
  user_pool_id          = aws_cognito_user_pool.main.id
  certificate_arn       = aws_acm_certificate_validation.main.certificate_arn # wildcard *.<domain_name>
  managed_login_version = 2
  # Cognito only accepts a custom domain whose parent domain already resolves (the apex alias in dns.tf).
  depends_on = [aws_route53_record.app]
  lifecycle {
    precondition {
      condition     = var.region == "us-east-1"
      error_message = "A Cognito custom domain needs its ACM certificate in us-east-1."
    }
  }
}
# Cognito serves the domain from CloudFront.
resource "aws_route53_record" "auth" {
  zone_id = aws_route53_zone.main.zone_id
  name    = local.auth_host
  type    = "A"
  alias {
    name                   = aws_cognito_user_pool_domain.main.cloudfront_distribution
    zone_id                = aws_cognito_user_pool_domain.main.cloudfront_distribution_zone_id
    evaluate_target_health = false
  }
}
# Managed login (version 2) shows nothing until the client has a branding style; Cognito's defaults are enough.
resource "aws_cognito_managed_login_branding" "web" {
  user_pool_id                = aws_cognito_user_pool.main.id
  client_id                   = aws_cognito_user_pool_client.web.id
  use_cognito_provided_values = true
}
