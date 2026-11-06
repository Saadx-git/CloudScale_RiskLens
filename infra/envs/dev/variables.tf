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
  default = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
}

variable "release_key" {
  type        = string
  description = "S3 key of the backend release zip (releases/backend-<git_sha>.zip)"
}

variable "pandas_layer_arn" {
  type    = string
  default = "arn:aws:lambda:us-east-1:336392948345:layer:AWSSDKPandas-Python312-Arm64:29"
}
