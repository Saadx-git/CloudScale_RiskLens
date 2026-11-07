output "account_id_check" {
  value     = data.aws_caller_identity.me.account_id
  sensitive = true
}

output "alb_dns_name" { value = module.compute.alb_dns_name }
output "market_url" { value = module.api_gateway.market_url }
output "cognito_pool_id" { value = module.auth.pool_id }
output "cognito_client_id" { value = module.auth.client_id }
output "cognito_domain" { value = module.auth.domain }

output "site_url" { value = "https://${module.cdn.domain_name}" }
output "cloudfront_distribution_id" { value = module.cdn.distribution_id }

output "forecast_endpoint" { value = try(module.ml[0].endpoint_name, null) }

output "name_servers" { value = module.dns.name_servers }
output "app_url" { value = module.dns.app_host == "" ? null : "https://${module.dns.app_host}" }
output "api_url" { value = module.dns.api_host == "" ? null : "https://${module.dns.api_host}" }
