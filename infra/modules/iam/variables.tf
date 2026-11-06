variable "region" {
  type    = string
  default = "us-east-1"
}

variable "bedrock_resource_arns" {
  type        = list(string)
  default     = []
  description = "Exact model / inference-profile ARNs for bedrock:InvokeModel. Statement is omitted while empty."
}

# AWS-owned SageMaker XGBoost image repository for us-east-1 (public AWS account, not ours)
variable "sagemaker_xgboost_repo_arn" {
  type    = string
  default = "arn:aws:ecr:us-east-1:683313688378:repository/sagemaker-xgboost"
}
