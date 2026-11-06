resource "aws_security_group" "alb" {
  name        = "${var.name}-sg-alb"
  description = "ALB"
  vpc_id      = aws_vpc.main.id
  tags        = { Name = "${var.name}-sg-alb" }
}

resource "aws_security_group" "app" {
  name        = "${var.name}-sg-app"
  description = "EC2 app tier"
  vpc_id      = aws_vpc.main.id
  tags        = { Name = "${var.name}-sg-app" }
}

resource "aws_security_group" "lambda" {
  name        = "${var.name}-sg-lambda"
  description = "VPC Lambdas"
  vpc_id      = aws_vpc.main.id
  tags        = { Name = "${var.name}-sg-lambda" }
}

resource "aws_security_group" "db" {
  name        = "${var.name}-sg-db"
  description = "RDS"
  vpc_id      = aws_vpc.main.id
  tags        = { Name = "${var.name}-sg-db" }
}

resource "aws_security_group" "nat" {
  name        = "${var.name}-sg-nat"
  description = "NAT instance"
  vpc_id      = aws_vpc.main.id
  tags        = { Name = "${var.name}-sg-nat" }
}

# sg-alb
resource "aws_vpc_security_group_ingress_rule" "alb_http" {
  security_group_id = aws_security_group.alb.id
  ip_protocol       = "tcp"
  from_port         = 80
  to_port           = 80
  cidr_ipv4         = "0.0.0.0/0"
}

resource "aws_vpc_security_group_ingress_rule" "alb_https" {
  security_group_id = aws_security_group.alb.id
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  cidr_ipv4         = "0.0.0.0/0"
}

resource "aws_vpc_security_group_egress_rule" "alb_to_app" {
  security_group_id            = aws_security_group.alb.id
  ip_protocol                  = "tcp"
  from_port                    = 8000
  to_port                      = 8000
  referenced_security_group_id = aws_security_group.app.id
}

# sg-app
resource "aws_vpc_security_group_ingress_rule" "app_from_alb" {
  security_group_id            = aws_security_group.app.id
  ip_protocol                  = "tcp"
  from_port                    = 8000
  to_port                      = 8000
  referenced_security_group_id = aws_security_group.alb.id
}

resource "aws_vpc_security_group_egress_rule" "app_https" {
  security_group_id = aws_security_group.app.id
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  cidr_ipv4         = "0.0.0.0/0"
}

resource "aws_vpc_security_group_egress_rule" "app_to_db" {
  security_group_id            = aws_security_group.app.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  referenced_security_group_id = aws_security_group.db.id
}

# sg-lambda
resource "aws_vpc_security_group_egress_rule" "lambda_https" {
  security_group_id = aws_security_group.lambda.id
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  cidr_ipv4         = "0.0.0.0/0"
}

resource "aws_vpc_security_group_egress_rule" "lambda_to_db" {
  security_group_id            = aws_security_group.lambda.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  referenced_security_group_id = aws_security_group.db.id
}

# sg-db (no egress)
resource "aws_vpc_security_group_ingress_rule" "db_from_app" {
  security_group_id            = aws_security_group.db.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  referenced_security_group_id = aws_security_group.app.id
}

resource "aws_vpc_security_group_ingress_rule" "db_from_lambda" {
  security_group_id            = aws_security_group.db.id
  ip_protocol                  = "tcp"
  from_port                    = 5432
  to_port                      = 5432
  referenced_security_group_id = aws_security_group.lambda.id
}

# sg-nat: app subnets (10.20.10.0/23 covers app-a + app-b) in, internet out
resource "aws_vpc_security_group_ingress_rule" "nat_http" {
  security_group_id = aws_security_group.nat.id
  ip_protocol       = "tcp"
  from_port         = 80
  to_port           = 80
  cidr_ipv4         = "10.20.10.0/23"
}

resource "aws_vpc_security_group_ingress_rule" "nat_https" {
  security_group_id = aws_security_group.nat.id
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  cidr_ipv4         = "10.20.10.0/23"
}

resource "aws_vpc_security_group_egress_rule" "nat_http" {
  security_group_id = aws_security_group.nat.id
  ip_protocol       = "tcp"
  from_port         = 80
  to_port           = 80
  cidr_ipv4         = "0.0.0.0/0"
}

resource "aws_vpc_security_group_egress_rule" "nat_https" {
  security_group_id = aws_security_group.nat.id
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  cidr_ipv4         = "0.0.0.0/0"
}
