data "aws_caller_identity" "me" {}

resource "aws_sqs_queue" "dlq" {
  name                      = "risklens-analysis-jobs-dlq"
  message_retention_seconds = 1209600
  sqs_managed_sse_enabled   = true
}

resource "aws_sqs_queue" "jobs" {
  name                       = "risklens-analysis-jobs"
  visibility_timeout_seconds = 1800 # 6 x the 300 s analysis-worker timeout
  message_retention_seconds  = 86400
  sqs_managed_sse_enabled    = true
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.dlq.arn
    maxReceiveCount     = 3
  })
}

resource "aws_sns_topic" "risk_alerts" {
  name = "risklens-risk-alerts"
}

resource "aws_sns_topic" "ops_alarms" {
  name = "risklens-ops-alarms"
}

data "aws_iam_policy_document" "ops_alarms" {
  statement {
    sid       = "AllowAlarmsAndBudgets"
    actions   = ["sns:Publish"]
    resources = [aws_sns_topic.ops_alarms.arn]
    principals {
      type        = "Service"
      identifiers = ["cloudwatch.amazonaws.com", "budgets.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.me.account_id]
    }
  }
}

resource "aws_sns_topic_policy" "ops_alarms" {
  arn    = aws_sns_topic.ops_alarms.arn
  policy = data.aws_iam_policy_document.ops_alarms.json
}

resource "aws_sns_topic_subscription" "ops_email" {
  for_each  = toset(var.ops_emails)
  topic_arn = aws_sns_topic.ops_alarms.arn
  protocol  = "email"
  endpoint  = each.value
}
