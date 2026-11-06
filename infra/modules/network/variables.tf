variable "name" {
  type    = string
  default = "risklens"
}

variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "azs" {
  type    = list(string)
  default = ["us-east-1a", "us-east-1b"]
}

variable "region" {
  type    = string
  default = "us-east-1"
}

variable "nat_instance_type" {
  type    = string
  default = "t4g.micro" # t4g.nano is not Free-Tier-eligible on this account
}
