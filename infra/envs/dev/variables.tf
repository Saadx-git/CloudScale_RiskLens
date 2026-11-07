variable "region" {
  type    = string
  default = "us-east-1"
}

variable "aws_profile" {
  type    = string
  default = "risklens"
}

variable "ops_emails" {
  type        = list(string)
  description = "Team emails for ops-alarms SNS"
  default     = []
}

variable "bedrock_resource_arns" {
  type        = list(string)
  default     = []
  description = "Exact Bedrock model / inference-profile ARNs (set after confirming model access)"
}

variable "frontend_origins" {
  type    = list(string)
  default = ["http://localhost:5173"]
}

variable "callback_urls" {
  type    = list(string)
  default = ["http://localhost:5173/callback"]
}

variable "logout_urls" {
  type    = list(string)
  default = ["http://localhost:5173/"]
}

variable "bedrock_model_id" {
  type    = string
  default = "us.amazon.nova-2-lite-v1:0"
}

variable "release_key" {
  type        = string
  description = "S3 key of the backend release zip (releases/backend-<git_sha>.zip)"
}

variable "pandas_layer_arn" {
  type    = string
  default = "arn:aws:lambda:us-east-1:336392948345:layer:AWSSDKPandas-Python312-Arm64:29"
}

variable "forecast_model_data_url" {
  type        = string
  default     = ""
  description = "s3 URL of the trained forecast model.tar.gz. Empty keeps module.ml off (no endpoint)."
}

variable "domain_name" {
  type        = string
  default     = ""
  description = "Apex/zone name (e.g. example.com). Empty disables all custom DNS/HTTPS resources."
}

variable "hosted_zone_mode" {
  type        = string
  default     = "create"
  description = "create a Route 53 zone for domain_name, or use an existing one"
  validation {
    condition     = contains(["create", "existing"], var.hosted_zone_mode)
    error_message = "hosted_zone_mode must be create or existing."
  }
}
