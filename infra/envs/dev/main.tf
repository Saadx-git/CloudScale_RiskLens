module "network" {
  source = "../../modules/network"
  region = var.region
}

module "iam" {
  source                = "../../modules/iam"
  region                = var.region
  bedrock_resource_arns = var.bedrock_resource_arns
}

module "storage" {
  source           = "../../modules/storage"
  frontend_origins = var.frontend_origins
}

module "database" {
  source        = "../../modules/database"
  db_subnet_ids = module.network.db_subnet_ids
  sg_db_id      = module.network.sg_db_id
}

module "auth" {
  source        = "../../modules/auth"
  callback_urls = concat(var.callback_urls, ["https://${module.cdn.domain_name}/callback"], module.dns.app_host == "" ? [] : ["https://${module.dns.app_host}/callback"])
  logout_urls   = concat(var.logout_urls, ["https://${module.cdn.domain_name}/"], module.dns.app_host == "" ? [] : ["https://${module.dns.app_host}/"])
}

module "messaging" {
  source     = "../../modules/messaging"
  ops_emails = var.ops_emails
}

locals {
  acct = data.aws_caller_identity.me.account_id
}

module "compute" {
  source                = "../../modules/compute"
  region                = var.region
  vpc_id                = module.network.vpc_id
  public_subnet_ids     = module.network.public_subnet_ids
  app_subnet_ids        = module.network.app_subnet_ids
  sg_alb_id             = module.network.sg_alb_id
  certificate_arn       = module.dns.certificate_arn
  https_enabled         = var.domain_name != ""
  sg_app_id             = module.network.sg_app_id
  instance_profile_name = module.iam.ec2_app_instance_profile
  data_bucket           = module.storage.bucket_names["data"]
  release_key           = var.release_key
  app_env = {
    DB_HOST            = module.database.address
    DB_NAME            = "risklens"
    DB_USER            = "risklens"
    DB_SSL             = "1"
    DB_PASSWORD_PARAM  = module.database.password_param
    COGNITO_POOL_ID    = module.auth.pool_id
    COGNITO_CLIENT_ID  = module.auth.client_id
    UPLOADS_BUCKET     = module.storage.bucket_names["uploads"]
    REPORTS_BUCKET     = module.storage.bucket_names["reports"]
    DATA_BUCKET        = module.storage.bucket_names["data"]
    JOBS_QUEUE_URL     = module.messaging.queue_url
    ALERTS_TOPIC_ARN   = module.messaging.alerts_topic_arn
    SAGEMAKER_ENDPOINT = "risklens-forecast"
    BEDROCK_MODEL_ID   = var.bedrock_model_id
    FRONTEND_ORIGIN    = var.frontend_origins[0]
  }
}

module "lambdas" {
  source             = "../../modules/lambdas"
  app_subnet_ids     = module.network.app_subnet_ids
  sg_lambda_id       = module.network.sg_lambda_id
  role_arns          = module.iam.lambda_role_arns
  dist_dir           = "${path.root}/../../../dist"
  pandas_layer_arn   = var.pandas_layer_arn
  db_host            = module.database.address
  data_bucket        = module.storage.bucket_names["data"]
  data_bucket_arn    = module.storage.bucket_arns["data"]
  uploads_bucket     = module.storage.bucket_names["uploads"]
  uploads_bucket_arn = module.storage.bucket_arns["uploads"]
  reports_bucket     = module.storage.bucket_names["reports"]
  queue_arn          = module.messaging.queue_arn
  queue_url          = module.messaging.queue_url
  alerts_topic_arn   = module.messaging.alerts_topic_arn
  bedrock_model_id   = var.bedrock_model_id
}

module "scheduler" {
  source      = "../../modules/scheduler"
  fetcher_arn = module.lambdas.function_arns["price-fetcher"]
  role_arn    = module.iam.scheduler_role_arn
}

module "api_gateway" {
  source               = "../../modules/api_gateway"
  lambda_invoke_arn    = module.lambdas.market_api_invoke_arn
  lambda_function_name = module.lambdas.function_names["market-api"]
}

module "cdn" {
  source                 = "../../modules/cdn"
  frontend_bucket        = module.storage.bucket_names["frontend"]
  frontend_bucket_arn    = module.storage.bucket_arns["frontend"]
  frontend_bucket_domain = module.storage.bucket_domains["frontend"]
  reports_bucket         = module.storage.bucket_names["reports"]
  reports_bucket_arn     = module.storage.bucket_arns["reports"]
  reports_bucket_domain  = module.storage.bucket_domains["reports"]
  alb_dns_name           = module.compute.alb_dns_name
  aliases                = module.dns.app_host == "" ? [] : [module.dns.app_host]
  certificate_arn        = module.dns.certificate_arn
  api_origin_domain      = module.dns.api_host
}

module "dns" {
  source                 = "../../modules/dns"
  domain_name            = var.domain_name
  hosted_zone_mode       = var.hosted_zone_mode
  cloudfront_domain_name = module.cdn.domain_name
  alb_dns_name           = module.compute.alb_dns_name
  alb_zone_id            = module.compute.alb_zone_id
}

# Runtime config the SPA loads from /config.json (kept outside the cdn module to avoid a cycle with auth)
resource "aws_s3_object" "config" {
  bucket       = module.storage.bucket_names["frontend"]
  key          = "config.json"
  content_type = "application/json"
  content = jsonencode({
    apiBaseUrl      = "/api/v1"
    marketApiUrl    = module.api_gateway.market_url
    cognitoDomain   = module.auth.domain
    cognitoClientId = module.auth.client_id
    cognitoPoolId   = module.auth.pool_id
    region          = var.region
  })
}

module "monitoring" {
  source         = "../../modules/monitoring"
  region         = var.region
  asg_name       = module.compute.asg_name
  alb_arn_suffix = module.compute.alb_arn_suffix
  tg_arn_suffix  = module.compute.target_group_arn_suffix
  lambda_names   = module.lambdas.function_names
  dlq_name       = module.messaging.dlq_name
  rds_id         = module.database.identifier
  ops_topic_arn  = module.messaging.ops_topic_arn
}

module "ml" {
  count              = var.forecast_model_data_url == "" ? 0 : 1
  source             = "../../modules/ml"
  model_data_url     = var.forecast_model_data_url
  execution_role_arn = module.iam.sagemaker_role_arn
}
