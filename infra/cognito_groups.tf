# Roles (HIF-145): the web app reads a user's role from their Cognito groups (cognito:groups in the token, read by
# platform_api.services.auth). The names must match roleFromGroups in apps/platform/web/src/app/roles.ts.
locals {
  # Precedence follows ROLES in roles.ts: a user in several groups gets the lowest number.
  cognito_roles = {
    evaluador = { precedence = 1, description = "Evaluador del SEA" }
    titular   = { precedence = 2, description = "Titular de un proyecto" }
    vecino    = { precedence = 3, description = "Vecino o vecina" }
  }
  # One demo user per role, for the rehearsal and the judges. The repository is public, so their e-mails are not in
  # it: each is an SSM parameter /<project>/cognito-demo-users/<role> set by hand (infra/README.md). Reading them here
  # means every apply, a laptop's or the deploy workflow's, sees the same users; no parameter, no demo user.
  # Parameters under the path whose last segment is not a role are ignored.
  cognito_demo_emails = {
    for i, path in data.aws_ssm_parameters_by_path.cognito_demo_users.names :
    basename(path) => data.aws_ssm_parameters_by_path.cognito_demo_users.values[i]
    if contains(keys(local.cognito_roles), basename(path))
  }
  # The roles alone drive for_each; the addresses stay sensitive, so plans (and the public workflow logs) hide them.
  cognito_demo_roles = toset(keys(local.cognito_demo_emails))
}

data "aws_ssm_parameters_by_path" "cognito_demo_users" {
  path = "/${local.name}/cognito-demo-users"
}

resource "aws_cognito_user_group" "role" {
  for_each     = local.cognito_roles
  user_pool_id = aws_cognito_user_pool.main.id
  name         = each.key
  description  = each.value.description
  precedence   = each.value.precedence
}

# No password is set here, so none is in the state: Cognito e-mails each demo user a temporary password and the
# first sign-in asks for a new one.
resource "aws_cognito_user" "demo" {
  for_each     = local.cognito_demo_roles
  user_pool_id = aws_cognito_user_pool.main.id
  username     = local.cognito_demo_emails[each.key]
  attributes = {
    email          = local.cognito_demo_emails[each.key]
    email_verified = "true"
  }
  desired_delivery_mediums = ["EMAIL"]
}

resource "aws_cognito_user_in_group" "demo" {
  for_each     = local.cognito_demo_roles
  user_pool_id = aws_cognito_user_pool.main.id
  group_name   = aws_cognito_user_group.role[each.key].name
  username     = aws_cognito_user.demo[each.key].username
}
