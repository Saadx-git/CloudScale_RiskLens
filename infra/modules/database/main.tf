resource "random_password" "db" {
  length  = 28
  special = false
}

resource "aws_db_subnet_group" "main" {
  name       = "risklens-db"
  subnet_ids = var.db_subnet_ids
}

resource "aws_db_parameter_group" "pg16" {
  name   = "risklens-pg16"
  family = "postgres16"
  parameter {
    name         = "rds.force_ssl"
    value        = "1"
    apply_method = "immediate"
  }
}

resource "aws_db_instance" "main" {
  identifier              = "risklens-db"
  engine                  = "postgres"
  engine_version          = "16"
  instance_class          = var.instance_class
  allocated_storage       = 20
  storage_type            = "gp3"
  storage_encrypted       = true
  db_name                 = "risklens"
  username                = "risklens"
  password                = random_password.db.result
  multi_az                = false
  availability_zone       = var.availability_zone
  publicly_accessible     = false
  db_subnet_group_name    = aws_db_subnet_group.main.name
  vpc_security_group_ids  = [var.sg_db_id]
  parameter_group_name    = aws_db_parameter_group.pg16.name
  backup_retention_period = 1
  skip_final_snapshot     = true
  deletion_protection     = false
  apply_immediately       = true
  copy_tags_to_snapshot   = true
}

resource "aws_ssm_parameter" "password" {
  name  = "/risklens/db/password"
  type  = "SecureString"
  value = random_password.db.result
}

resource "aws_ssm_parameter" "host" {
  name  = "/risklens/db/host"
  type  = "String"
  value = aws_db_instance.main.address
}
