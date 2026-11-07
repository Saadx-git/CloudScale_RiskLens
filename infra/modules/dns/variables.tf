variable "domain_name" {
  type    = string
  default = ""
}

variable "hosted_zone_mode" {
  type    = string
  default = "create"
}

variable "cloudfront_domain_name" { type = string }
variable "alb_dns_name" { type = string }
variable "alb_zone_id" { type = string }
