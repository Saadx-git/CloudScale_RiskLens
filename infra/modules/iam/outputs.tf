output "ec2_app_instance_profile" { value = aws_iam_instance_profile.ec2_app.name }
output "ec2_app_role_arn" { value = aws_iam_role.ec2_app.arn }
output "lambda_role_arns" { value = { for k, r in aws_iam_role.lambda : k => r.arn } }
output "sagemaker_role_arn" { value = aws_iam_role.sagemaker.arn }
output "scheduler_role_arn" { value = aws_iam_role.scheduler.arn }
