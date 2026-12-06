# Extra Route 53 records (infra/dns.tf); names are relative to domain_name (territoria.hedgie.cl).
# Resend verification for notifications.territoria.hedgie.cl (DKIM, and the SPF/return-path CNAMEs). Public DNS data,
# committed on purpose (.gitignore has an exception for this file): CI applies with no local tfvars and would delete
# records that only lived in a local file.
extra_dns_records = [
  {
    name = "resend._domainkey.notifications"
    type = "TXT"
    records = [
      "p=MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQDuJ92jwpqrjWNWjBupMjvPMyW1GbSysMbtwFg4YBd1DpOokaVfGMRIttLi7d3EuGIujmKqWT3Ewg7Y5l6G8hIozS5gI79fB0gyDiy3V/+LU3RKDSh71mZd76uARklZg4ExjSoZdvJLriaBSYlGFW7f4r6LJp7cBp5/sxoG4lomFQIDAQAB",
    ]
  },
  {
    name    = "rsend.notifications"
    type    = "CNAME"
    records = ["rsend-sae1.forge.rmta.net"]
  },
  {
    name    = "send.notifications"
    type    = "CNAME"
    records = ["send.forge.rmta.net"]
  },
]
