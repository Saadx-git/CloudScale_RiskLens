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
