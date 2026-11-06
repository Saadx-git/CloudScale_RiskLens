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
  callback_urls = var.callback_urls
  logout_urls   = var.logout_urls
}

module "messaging" {
  source     = "../../modules/messaging"
  ops_emails = var.ops_emails
}
