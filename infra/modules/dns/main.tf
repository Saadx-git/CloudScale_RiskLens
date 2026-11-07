# Everything here is gated on domain_name; empty means no resources.
locals {
  on     = var.domain_name != ""
  app    = "app.${var.domain_name}"
  api    = "api.${var.domain_name}"
  zone   = local.on ? (var.hosted_zone_mode == "create" ? aws_route53_zone.main[0].zone_id : data.aws_route53_zone.existing[0].zone_id) : ""
  cf_zid = "Z2FDTNDATAQYW2" # fixed hosted zone id of all CloudFront distributions
}

resource "aws_route53_zone" "main" {
  count = local.on && var.hosted_zone_mode == "create" ? 1 : 0
  name  = var.domain_name
}

data "aws_route53_zone" "existing" {
  count = local.on && var.hosted_zone_mode == "existing" ? 1 : 0
  name  = var.domain_name
}

# One certificate for both names (CloudFront and the ALB are both in us-east-1)
resource "aws_acm_certificate" "main" {
  count                     = local.on ? 1 : 0
  domain_name               = local.app
  subject_alternative_names = [local.api]
  validation_method         = "DNS"
  lifecycle { create_before_destroy = true }
}

resource "aws_route53_record" "validation" {
  for_each = local.on ? {
    for o in aws_acm_certificate.main[0].domain_validation_options : o.domain_name => o
  } : {}
  zone_id         = local.zone
  name            = each.value.resource_record_name
  type            = each.value.resource_record_type
  records         = [each.value.resource_record_value]
  ttl             = 60
  allow_overwrite = true
}

# Blocks until the NS records at the registrar point at this zone
resource "aws_acm_certificate_validation" "main" {
  count                   = local.on ? 1 : 0
  certificate_arn         = aws_acm_certificate.main[0].arn
  validation_record_fqdns = [for r in aws_route53_record.validation : r.fqdn]
}

resource "aws_route53_record" "app" {
  for_each = local.on ? toset(["A", "AAAA"]) : toset([])
  zone_id  = local.zone
  name     = local.app
  type     = each.key
  alias {
    name                   = var.cloudfront_domain_name
    zone_id                = local.cf_zid
    evaluate_target_health = false
  }
}

resource "aws_route53_record" "api" {
  for_each = local.on ? toset(["A"]) : toset([]) # ALB is IPv4-only
  zone_id  = local.zone
  name     = local.api
  type     = each.key
  alias {
    name                   = var.alb_dns_name
    zone_id                = var.alb_zone_id
    evaluate_target_health = true
  }
}
