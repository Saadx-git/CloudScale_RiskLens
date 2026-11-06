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
