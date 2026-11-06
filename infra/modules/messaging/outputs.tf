output "queue_url" { value = aws_sqs_queue.jobs.url }
output "queue_arn" { value = aws_sqs_queue.jobs.arn }
output "dlq_name" { value = aws_sqs_queue.dlq.name }
output "alerts_topic_arn" { value = aws_sns_topic.risk_alerts.arn }
output "ops_topic_arn" { value = aws_sns_topic.ops_alarms.arn }
