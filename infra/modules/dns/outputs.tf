output "certificate_arn" { value = local.on ? aws_acm_certificate_validation.main[0].certificate_arn : "" }
output "app_host" { value = local.on ? local.app : "" }
output "api_host" { value = local.on ? local.api : "" }
output "name_servers" { value = local.on ? (var.hosted_zone_mode == "create" ? aws_route53_zone.main[0].name_servers : data.aws_route53_zone.existing[0].name_servers) : [] }
