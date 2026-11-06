output "address" { value = aws_db_instance.main.address }
output "identifier" { value = aws_db_instance.main.identifier }
output "password_param" { value = aws_ssm_parameter.password.name }
