# Sign-in (ADR-0026): one Cognito user pool, people sign in with their e-mail through the managed login pages,
# and the web app is a public client using the authorization code grant with PKCE (no client secret). The API
# verifies the access tokens; it gets the pool's coordinates as plain env vars (none of them is secret).

resource "random_id" "auth_domain" {
  byte_length = 4
}

locals {
  # Cognito redirects back to the app's root after sign-in and sign-out (apps/platform/web/src/api/cognito.ts).
  auth_redirect_urls = concat([for host in values(local.app_hosts) : "https://${host}/"], var.cognito_local_redirect_urls)

  # Managed login prefixes are global per region and may not contain "aws", "amazon" or "cognito".
  auth_domain = "${aws_cognito_user_pool_domain.main.domain}.auth.${var.region}.amazoncognito.com"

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

  # Cognito's own sender: no SES setup, but a small daily quota (see infra/README.md before inviting many people).
  email_configuration {
    email_sending_account = "COGNITO_DEFAULT"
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
  domain                = "${local.name}-auth-${random_id.auth_domain.hex}"
  user_pool_id          = aws_cognito_user_pool.main.id
  managed_login_version = 2
}

# Managed login (version 2) shows nothing until the client has a branding style; Cognito's defaults are enough.
resource "aws_cognito_managed_login_branding" "web" {
  user_pool_id                = aws_cognito_user_pool.main.id
  client_id                   = aws_cognito_user_pool_client.web.id
  use_cognito_provided_values = true
}
