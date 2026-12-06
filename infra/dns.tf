# Public hosted zone for var.domain_name. Alonso delegates it with NS records at hedgie.cl (outside AWS),
# using the name_servers output. ACM DNS validation can only finish after that delegation is live.

resource "aws_route53_zone" "main" {
  name    = var.domain_name
  comment = "${local.name}: delegated from hedgie.cl"
}

resource "aws_acm_certificate" "main" {
  domain_name               = var.domain_name
  subject_alternative_names = ["*.${var.domain_name}"]
  validation_method         = "DNS"

  lifecycle {
    create_before_destroy = true
  }
}

# The apex and the wildcard share one validation CNAME, hence the map keyed by domain and allow_overwrite.
resource "aws_route53_record" "certificate_validation" {
  for_each = {
    for o in aws_acm_certificate.main.domain_validation_options : o.domain_name => {
      name   = o.resource_record_name
      record = o.resource_record_value
      type   = o.resource_record_type
    }
  }

  zone_id         = aws_route53_zone.main.zone_id
  name            = each.value.name
  type            = each.value.type
  records         = [each.value.record]
  ttl             = 60
  allow_overwrite = true
}

resource "aws_acm_certificate_validation" "main" {
  certificate_arn         = aws_acm_certificate.main.arn
  validation_record_fqdns = [for r in aws_route53_record.certificate_validation : r.fqdn]
}

resource "aws_route53_record" "app" {
  for_each = local.app_hosts

  zone_id = aws_route53_zone.main.zone_id
  name    = each.value
  type    = "A"

  alias {
    name                   = aws_lb.main.dns_name
    zone_id                = aws_lb.main.zone_id
    evaluate_target_health = true
  }
}

# Records that are not ours to derive, for example the SPF, DKIM and MX records Resend shows to verify the sending
# domain. They are public DNS data, so they are committed in infra/extra_dns_records.auto.tfvars (a git-ignored
# terraform.tfvars would not reach CI, and the next CI apply would delete them).
resource "aws_route53_record" "extra" {
  for_each = { for r in var.extra_dns_records : "${r.name}|${r.type}" => r }
  zone_id  = aws_route53_zone.main.zone_id
  name     = each.value.name == "" ? var.domain_name : "${each.value.name}.${var.domain_name}"
  type     = each.value.type
  ttl      = each.value.ttl
  records  = each.value.records
}
