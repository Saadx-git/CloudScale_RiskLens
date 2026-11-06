variable "asg_name" { type = string }
variable "alb_arn_suffix" { type = string }
variable "tg_arn_suffix" { type = string }
variable "lambda_names" { type = map(string) }
variable "queue_name" {
  type    = string
  default = "risklens-analysis-jobs"
}
variable "dlq_name" { type = string }
variable "rds_id" { type = string }
variable "ops_topic_arn" { type = string }
variable "sagemaker_endpoint" {
  type    = string
  default = "risklens-forecast"
}
variable "region" {
  type    = string
  default = "us-east-1"
}
