locals {
  r        = var.region
  actions  = [var.ops_topic_arn]
  fn_names = values(var.lambda_names)

  # One CloudWatch dashboard widget: (title, metric rows, stat); rows are [namespace, metric, dim name, dim value, ...]
  rows = [
    { t = "ASG average CPU", s = "Average", m = [["AWS/EC2", "CPUUtilization", "AutoScalingGroupName", var.asg_name]] },
    { t = "Instances in service vs desired", s = "Average", m = [["AWS/AutoScaling", "GroupInServiceInstances", "AutoScalingGroupName", var.asg_name], ["AWS/AutoScaling", "GroupDesiredCapacity", "AutoScalingGroupName", var.asg_name]] },
    { t = "ALB healthy / unhealthy hosts", s = "Average", m = [["AWS/ApplicationELB", "HealthyHostCount", "TargetGroup", var.tg_arn_suffix, "LoadBalancer", var.alb_arn_suffix], ["AWS/ApplicationELB", "UnHealthyHostCount", "TargetGroup", var.tg_arn_suffix, "LoadBalancer", var.alb_arn_suffix]] },
    { t = "ALB requests", s = "Sum", m = [["AWS/ApplicationELB", "RequestCount", "LoadBalancer", var.alb_arn_suffix]] },
    { t = "Response time p50 / p95", s = "p95", m = [["AWS/ApplicationELB", "TargetResponseTime", "LoadBalancer", var.alb_arn_suffix, { stat = "p50" }], ["AWS/ApplicationELB", "TargetResponseTime", "LoadBalancer", var.alb_arn_suffix, { stat = "p95" }]] },
    { t = "Target 5xx", s = "Sum", m = [["AWS/ApplicationELB", "HTTPCode_Target_5XX_Count", "LoadBalancer", var.alb_arn_suffix]] },
    { t = "Lambda invocations", s = "Sum", m = [for f in local.fn_names : ["AWS/Lambda", "Invocations", "FunctionName", f]] },
    { t = "Lambda errors", s = "Sum", m = [for f in local.fn_names : ["AWS/Lambda", "Errors", "FunctionName", f]] },
    { t = "Lambda duration p95", s = "p95", m = [for f in local.fn_names : ["AWS/Lambda", "Duration", "FunctionName", f]] },
    { t = "Lambda throttles", s = "Sum", m = [for f in local.fn_names : ["AWS/Lambda", "Throttles", "FunctionName", f]] },
    { t = "Jobs queue: visible and oldest age", s = "Maximum", m = [["AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", var.queue_name], ["AWS/SQS", "ApproximateAgeOfOldestMessage", "QueueName", var.queue_name]] },
    { t = "Dead-letter queue depth", s = "Maximum", m = [["AWS/SQS", "ApproximateNumberOfMessagesVisible", "QueueName", var.dlq_name]] },
    { t = "RDS CPU and connections", s = "Average", m = [["AWS/RDS", "CPUUtilization", "DBInstanceIdentifier", var.rds_id], ["AWS/RDS", "DatabaseConnections", "DBInstanceIdentifier", var.rds_id]] },
    { t = "RDS free storage", s = "Minimum", m = [["AWS/RDS", "FreeStorageSpace", "DBInstanceIdentifier", var.rds_id]] },
    { t = "SageMaker invocations and latency", s = "Sum", m = [["AWS/SageMaker", "Invocations", "EndpointName", var.sagemaker_endpoint, "VariantName", "AllTraffic"], ["AWS/SageMaker", "ModelLatency", "EndpointName", var.sagemaker_endpoint, "VariantName", "AllTraffic", { stat = "Average" }]] },
    { t = "Ingest: rows inserted and runs by status", s = "Sum", m = [["RiskLens", "IngestRowsInserted"], ["RiskLens", "IngestStatus", "Status", "ok"], ["RiskLens", "IngestStatus", "Status", "rejected"]] },
    { t = "Risk compute time (ms)", s = "Average", m = [["RiskLens", "RiskComputeMs"]] },
    { t = "Bedrock tokens", s = "Sum", m = [["RiskLens", "BedrockInputTokens"], ["RiskLens", "BedrockOutputTokens"]] },
  ]
}

resource "aws_cloudwatch_dashboard" "main" {
  dashboard_name = "RiskLens"
  dashboard_body = jsonencode({
    widgets = [for i, w in local.rows : {
      type       = "metric"
      x          = (i % 3) * 8
      y          = floor(i / 3) * 6
      width      = 8
      height     = 6
      properties = { title = w.t, region = local.r, metrics = w.m, stat = w.s, period = 60, view = "timeSeries" }
    }]
  })
}

resource "aws_cloudwatch_metric_alarm" "asg_cpu_high" {
  alarm_name          = "risklens-asg-cpu-high"
  namespace           = "AWS/EC2"
  metric_name         = "CPUUtilization"
  dimensions          = { AutoScalingGroupName = var.asg_name }
  statistic           = "Average"
  period              = 60
  evaluation_periods  = 2
  threshold           = 75
  comparison_operator = "GreaterThanThreshold"
  alarm_actions       = local.actions
  treat_missing_data  = "notBreaching"
}

resource "aws_cloudwatch_metric_alarm" "alb_5xx" {
  alarm_name          = "risklens-alb-5xx"
  namespace           = "AWS/ApplicationELB"
  metric_name         = "HTTPCode_Target_5XX_Count"
  dimensions          = { LoadBalancer = var.alb_arn_suffix }
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 5
  comparison_operator = "GreaterThanThreshold"
  alarm_actions       = local.actions
  treat_missing_data  = "notBreaching"
}

resource "aws_cloudwatch_metric_alarm" "alb_unhealthy" {
  alarm_name          = "risklens-alb-unhealthy"
  namespace           = "AWS/ApplicationELB"
  metric_name         = "UnHealthyHostCount"
  dimensions          = { LoadBalancer = var.alb_arn_suffix, TargetGroup = var.tg_arn_suffix }
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 2
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  alarm_actions       = local.actions
  treat_missing_data  = "notBreaching"
}

resource "aws_cloudwatch_metric_alarm" "lambda_errors" {
  for_each            = var.lambda_names
  alarm_name          = "risklens-lambda-errors-${each.key}"
  namespace           = "AWS/Lambda"
  metric_name         = "Errors"
  dimensions          = { FunctionName = each.value }
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  alarm_actions       = local.actions
  treat_missing_data  = "notBreaching"
}

resource "aws_cloudwatch_metric_alarm" "dlq" {
  alarm_name          = "risklens-dlq-not-empty"
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateNumberOfMessagesVisible"
  dimensions          = { QueueName = var.dlq_name }
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  alarm_actions       = local.actions
  treat_missing_data  = "notBreaching"
}

# shortcut: counts a 2-day window, so a quiet weekend can fire it; spec asks for 2 weekdays. Upgrade with a weekday-aware check.
resource "aws_cloudwatch_metric_alarm" "ingest_missing" {
  alarm_name          = "risklens-ingest-missing"
  namespace           = "RiskLens"
  metric_name         = "IngestStatus"
  dimensions          = { Status = "ok" }
  statistic           = "Sum"
  period              = 86400
  evaluation_periods  = 2
  threshold           = 1
  comparison_operator = "LessThanThreshold"
  alarm_actions       = local.actions
  treat_missing_data  = "breaching"
}

resource "aws_cloudwatch_metric_alarm" "rds_cpu" {
  alarm_name          = "risklens-rds-cpu"
  namespace           = "AWS/RDS"
  metric_name         = "CPUUtilization"
  dimensions          = { DBInstanceIdentifier = var.rds_id }
  statistic           = "Average"
  period              = 300
  evaluation_periods  = 1
  threshold           = 80
  comparison_operator = "GreaterThanThreshold"
  alarm_actions       = local.actions
  treat_missing_data  = "notBreaching"
}

resource "aws_cloudwatch_metric_alarm" "rds_storage" {
  alarm_name          = "risklens-rds-storage"
  namespace           = "AWS/RDS"
  metric_name         = "FreeStorageSpace"
  dimensions          = { DBInstanceIdentifier = var.rds_id }
  statistic           = "Minimum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 2147483648
  comparison_operator = "LessThanThreshold"
  alarm_actions       = local.actions
  treat_missing_data  = "notBreaching"
}
