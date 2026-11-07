variable "model_data_url" {
  type        = string
  description = "s3://.../model.tar.gz from the training job (or ml/train.py --local upload)"
}

variable "execution_role_arn" {
  type        = string
  description = "risklens-sagemaker-exec role ARN (module.iam)"
}

# AWS-owned built-in XGBoost image in us-east-1 (public AWS account, not ours)
variable "image_uri" {
  type    = string
  default = "683313688378.dkr.ecr.us-east-1.amazonaws.com/sagemaker-xgboost:1.7-1"
}
