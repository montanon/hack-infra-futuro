# Plain (non-secret) settings of the api containers that depend on where the app is deployed. The names are the
# ones platform_api.services.notifications.settings reads (prefix NOTIFY_).
locals {
  notify_env = [
    # Links in e-mails point to the public app, not to localhost.
    { name = "NOTIFY_APP_BASE_URL", value = "https://${local.app_hosts["platform"]}" },
    # The sending domain must be the one verified in Resend: a verified subdomain can only send from addresses at it.
    { name = "NOTIFY_FROM_EMAIL", value = "Territoria <${var.notify_from_local_part}@${var.notify_from_subdomain}.${var.domain_name}>" },
  ]

  # Model provider of the deployed agents (HIF-147). Velum is the preferred one; OpenAI is there to compare. The
  # code has defaults for every other PLATFORM_OPENAI_* option, so only the model is named.
  llm_env = [
    { name = "PLATFORM_LLM_PROVIDER", value = "velum" },
    { name = "PLATFORM_OPENAI_MODEL", value = "gpt-6-luna" },
  ]
}
