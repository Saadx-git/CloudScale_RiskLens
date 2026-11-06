variable "db_subnet_ids" { type = list(string) }
variable "sg_db_id" { type = string }

variable "availability_zone" {
  type    = string
  default = "us-east-1a"
}

variable "instance_class" {
  type    = string
  default = "db.t4g.micro"
}
