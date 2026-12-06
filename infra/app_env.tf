# Plain (non-secret) settings of the api containers that depend on where the app is deployed. The names are the
# ones platform_api.services.notifications.settings reads (prefix NOTIFY_).
locals {
  notify_env = [
    # Links in e-mails point to the public app, not to localhost.
    { name = "NOTIFY_APP_BASE_URL", value = "https://${local.app_hosts["platform"]}" },
    # The sending domain must be the one verified in Resend (the code's default is the same address).
    { name = "NOTIFY_FROM_EMAIL", value = "Territoria <${var.notify_from_local_part}@${var.domain_name}>" },
  ]
}
