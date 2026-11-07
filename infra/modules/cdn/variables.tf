variable "frontend_bucket" { type = string }
variable "frontend_bucket_arn" { type = string }
variable "frontend_bucket_domain" { type = string }
variable "reports_bucket" { type = string }
variable "reports_bucket_arn" { type = string }
variable "reports_bucket_domain" { type = string }
variable "alb_dns_name" { type = string }

variable "aliases" {
  type    = list(string)
  default = []
}

variable "certificate_arn" {
  type    = string
  default = ""
}

variable "api_origin_domain" {
  type        = string
  default     = ""
  description = "api.<domain>; when set the /api origin is reached over HTTPS (ALB redirects :80 once it has a certificate)"
}
