output "alb_dns_name" { value = aws_lb.api.dns_name }
output "alb_arn" { value = aws_lb.api.arn }
output "alb_arn_suffix" { value = aws_lb.api.arn_suffix }
output "alb_zone_id" { value = aws_lb.api.zone_id }
output "target_group_arn_suffix" { value = aws_lb_target_group.api.arn_suffix }
output "asg_name" { value = aws_autoscaling_group.app.name }
output "loadtest_key_param" { value = aws_ssm_parameter.loadtest_key.name }
