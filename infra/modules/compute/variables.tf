variable "vpc_id" { type = string }
variable "public_subnet_ids" { type = list(string) }
variable "app_subnet_ids" { type = list(string) }
variable "sg_alb_id" { type = string }
variable "sg_app_id" { type = string }
variable "instance_profile_name" { type = string }
variable "data_bucket" { type = string }

variable "release_key" {
  type        = string
  description = "S3 key of the backend release zip, e.g. releases/backend-<git_sha>.zip"
}

variable "app_env" {
  type        = map(string)
  description = "Non-secret environment for the backend (written to /etc/risklens.env)"
}

variable "region" {
  type    = string
  default = "us-east-1"
}

variable "instance_type" {
  type    = string
  default = "t3.micro"
}

variable "min_size" {
  type    = number
  default = 2
}

variable "desired_size" {
  type    = number
  default = 2
}

variable "max_size" {
  type    = number
  default = 4
}

variable "certificate_arn" {
  type        = string
  default     = ""
  description = "ACM certificate for api.<domain>; empty keeps the ALB on HTTP 80 (until bolt 10)"
}

variable "https_enabled" {
  type        = bool
  default     = false
  description = "Known-at-plan switch for the :443 listener (certificate_arn is unknown until ACM validates)"
}
