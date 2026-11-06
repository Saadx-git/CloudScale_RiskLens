variable "app_subnet_ids" { type = list(string) }
variable "sg_lambda_id" { type = string }
variable "role_arns" { type = map(string) }
variable "dist_dir" {
  type        = string
  description = "Folder holding <name>.zip files built by `make build-lambdas`"
}
variable "pandas_layer_arn" { type = string }
variable "db_host" { type = string }
variable "data_bucket" { type = string }
variable "data_bucket_arn" { type = string }
variable "uploads_bucket" { type = string }
variable "uploads_bucket_arn" { type = string }
variable "reports_bucket" { type = string }
variable "queue_arn" { type = string }
variable "queue_url" { type = string }
variable "alerts_topic_arn" { type = string }
variable "sagemaker_endpoint" {
  type    = string
  default = "risklens-forecast"
}
variable "bedrock_model_id" {
  type    = string
  default = ""
}
variable "worker_max_concurrency" {
  type        = number
  default     = 3
  description = "SQS scaling cap for analysis-worker (account limit is 10 concurrent, so no reserved concurrency)"
}
