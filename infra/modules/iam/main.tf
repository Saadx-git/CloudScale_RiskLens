data "aws_caller_identity" "me" {}

locals {
  acct = data.aws_caller_identity.me.account_id
  r    = var.region

  # Names are deterministic so IAM can be applied before the resources exist.
  data_bucket    = "arn:aws:s3:::risklens-data-${local.acct}"
  uploads_bucket = "arn:aws:s3:::risklens-uploads-${local.acct}"
  reports_bucket = "arn:aws:s3:::risklens-reports-${local.acct}"
  queue_arn      = "arn:aws:sqs:${local.r}:${local.acct}:risklens-analysis-jobs"
  alerts_topic   = "arn:aws:sns:${local.r}:${local.acct}:risklens-risk-alerts"
  endpoint_arn   = "arn:aws:sagemaker:${local.r}:${local.acct}:endpoint/risklens-forecast"
  ssm_all        = "arn:aws:ssm:${local.r}:${local.acct}:parameter/risklens/*"
  ssm_db         = "arn:aws:ssm:${local.r}:${local.acct}:parameter/risklens/db/*"
  ssm_fx         = "arn:aws:ssm:${local.r}:${local.acct}:parameter/risklens/fx/*"
  backend_logs   = "arn:aws:logs:${local.r}:${local.acct}:log-group:/risklens/backend:*"
  fetcher_arn    = "arn:aws:lambda:${local.r}:${local.acct}:function:risklens-price-fetcher"

  lambda_basic = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
  lambda_vpc   = "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

data "aws_iam_policy_document" "trust" {
  for_each = {
    ec2       = "ec2.amazonaws.com"
    lambda    = "lambda.amazonaws.com"
    sagemaker = "sagemaker.amazonaws.com"
    scheduler = "scheduler.amazonaws.com"
  }
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = [each.value]
    }
    # confused-deputy protection for services that call back into the account
    dynamic "condition" {
      for_each = contains(["sagemaker", "scheduler"], each.key) ? [1] : []
      content {
        test     = "StringEquals"
        variable = "aws:SourceAccount"
        values   = [local.acct]
      }
    }
  }
}

# ---------------- EC2 app ----------------
data "aws_iam_policy_document" "ec2_app" {
  statement {
    sid       = "ReadProjectParameters"
    actions   = ["ssm:GetParameter", "ssm:GetParameters"]
    resources = [local.ssm_all]
  }
  statement {
    sid       = "PresignedUploadTargets"
    actions   = ["s3:PutObject"]
    resources = ["${local.uploads_bucket}/uploads/*", "${local.data_bucket}/prices/manual/*"]
  }
  statement {
    sid       = "ReadReleasesAndReports"
    actions   = ["s3:GetObject"]
    resources = ["${local.data_bucket}/releases/*", "${local.reports_bucket}/reports/*"]
  }
  statement {
    sid       = "EnqueueJobs"
    actions   = ["sqs:SendMessage"]
    resources = [local.queue_arn]
  }
  statement {
    sid       = "ManageAlertSubscriptions"
    actions   = ["sns:Subscribe", "sns:Unsubscribe", "sns:SetSubscriptionAttributes", "sns:GetSubscriptionAttributes"]
    resources = [local.alerts_topic, "${local.alerts_topic}:*"]
  }
  statement {
    sid       = "DeleteAccountListOwnPrefixes"
    actions   = ["s3:ListBucket"]
    resources = [local.uploads_bucket, local.reports_bucket]
    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values   = ["uploads/*", "reports/*"]
    }
  }
  statement {
    sid       = "DeleteAccountObjects"
    actions   = ["s3:DeleteObject"]
    resources = ["${local.uploads_bucket}/uploads/*", "${local.reports_bucket}/reports/*"]
  }
  statement {
    sid       = "InvokeForecastEndpoint"
    actions   = ["sagemaker:InvokeEndpoint"]
    resources = [local.endpoint_arn]
  }
  dynamic "statement" {
    for_each = length(var.bedrock_resource_arns) > 0 ? [1] : []
    content {
      sid       = "InvokeConfiguredModel"
      actions   = ["bedrock:InvokeModel"]
      resources = var.bedrock_resource_arns
    }
  }
  statement {
    sid       = "BackendLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents", "logs:DescribeLogStreams"]
    resources = [local.backend_logs, trimsuffix(local.backend_logs, ":*")]
  }
  statement {
    sid       = "PutAppMetrics"
    actions   = ["cloudwatch:PutMetricData"]
    resources = ["*"] # PutMetricData does not support resource-level permissions; namespace is constrained below
    condition {
      test     = "StringEquals"
      variable = "cloudwatch:namespace"
      values   = ["RiskLens"]
    }
  }
}

resource "aws_iam_role" "ec2_app" {
  name               = "risklens-ec2-app"
  assume_role_policy = data.aws_iam_policy_document.trust["ec2"].json
}

resource "aws_iam_role_policy" "ec2_app" {
  name   = "risklens-ec2-app"
  role   = aws_iam_role.ec2_app.id
  policy = data.aws_iam_policy_document.ec2_app.json
}

resource "aws_iam_role_policy_attachment" "ec2_app_ssm" {
  role       = aws_iam_role.ec2_app.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "ec2_app" {
  name = "risklens-ec2-app"
  role = aws_iam_role.ec2_app.name
}

# ---------------- Lambdas ----------------
data "aws_iam_policy_document" "price_fetcher" {
  statement {
    actions   = ["s3:PutObject", "s3:GetObject"]
    resources = ["${local.data_bucket}/raw/*", "${local.data_bucket}/prices/daily/*"]
  }
  statement {
    actions   = ["s3:ListBucket"]
    resources = [local.data_bucket]
    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values   = ["raw/*", "raw/", "prices/daily/*", "prices/daily/"]
    }
  }
  statement {
    actions   = ["ssm:GetParameter"]
    resources = [local.ssm_fx]
  }
}

data "aws_iam_policy_document" "prices_ingest" {
  statement {
    actions   = ["cloudwatch:PutMetricData"]
    resources = ["*"] # PutMetricData has no resource-level permissions; namespace is constrained below
    condition {
      test     = "StringEquals"
      variable = "cloudwatch:namespace"
      values   = ["RiskLens"]
    }
  }
  statement {
    actions   = ["s3:GetObject"]
    resources = ["${local.data_bucket}/prices/*"]
  }
  statement {
    actions   = ["sqs:SendMessage"]
    resources = [local.queue_arn]
  }
  statement {
    actions   = ["ssm:GetParameter"]
    resources = [local.ssm_db]
  }
}

data "aws_iam_policy_document" "csv_ingest" {
  statement {
    actions   = ["s3:GetObject"]
    resources = ["${local.uploads_bucket}/uploads/*"]
  }
  statement {
    actions   = ["ssm:GetParameter"]
    resources = [local.ssm_db]
  }
}

data "aws_iam_policy_document" "analysis_worker" {
  statement {
    actions   = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes", "sqs:ChangeMessageVisibility"]
    resources = [local.queue_arn]
  }
  statement {
    actions   = ["sagemaker:InvokeEndpoint"]
    resources = [local.endpoint_arn]
  }
  dynamic "statement" {
    for_each = length(var.bedrock_resource_arns) > 0 ? [1] : []
    content {
      actions   = ["bedrock:InvokeModel"]
      resources = var.bedrock_resource_arns
    }
  }
  statement {
    actions   = ["s3:PutObject"]
    resources = ["${local.reports_bucket}/reports/*"]
  }
  statement {
    actions   = ["sns:Publish"]
    resources = [local.alerts_topic]
  }
  statement {
    actions   = ["ssm:GetParameter"]
    resources = [local.ssm_db]
  }
}

data "aws_iam_policy_document" "market_api" {
  statement {
    actions   = ["ssm:GetParameter"]
    resources = [local.ssm_db]
  }
}

locals {
  lambda_roles = {
    price-fetcher   = { doc = data.aws_iam_policy_document.price_fetcher.json, managed = local.lambda_basic }
    prices-ingest   = { doc = data.aws_iam_policy_document.prices_ingest.json, managed = local.lambda_vpc }
    csv-ingest      = { doc = data.aws_iam_policy_document.csv_ingest.json, managed = local.lambda_vpc }
    analysis-worker = { doc = data.aws_iam_policy_document.analysis_worker.json, managed = local.lambda_vpc }
    market-api      = { doc = data.aws_iam_policy_document.market_api.json, managed = local.lambda_vpc }
  }
}

resource "aws_iam_role" "lambda" {
  for_each           = local.lambda_roles
  name               = "risklens-lambda-${each.key}"
  assume_role_policy = data.aws_iam_policy_document.trust["lambda"].json
}

resource "aws_iam_role_policy" "lambda" {
  for_each = local.lambda_roles
  name     = "risklens-lambda-${each.key}"
  role     = aws_iam_role.lambda[each.key].id
  policy   = each.value.doc
}

resource "aws_iam_role_policy_attachment" "lambda_managed" {
  for_each   = local.lambda_roles
  role       = aws_iam_role.lambda[each.key].name
  policy_arn = each.value.managed
}

# ---------------- SageMaker execution ----------------
data "aws_iam_policy_document" "sagemaker" {
  statement {
    actions   = ["s3:GetObject"]
    resources = ["${local.data_bucket}/ml/*"]
  }
  statement {
    actions   = ["s3:ListBucket"]
    resources = [local.data_bucket]
    condition {
      test     = "StringLike"
      variable = "s3:prefix"
      values   = ["ml/*", "ml/"]
    }
  }
  statement {
    actions   = ["s3:PutObject"]
    resources = ["${local.data_bucket}/ml/forecast/output/*"]
  }
  statement {
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"] # GetAuthorizationToken has no resource-level permissions
  }
  statement {
    actions   = ["ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
    resources = [var.sagemaker_xgboost_repo_arn]
  }
  statement {
    actions   = ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["arn:aws:logs:${local.r}:${local.acct}:log-group:/aws/sagemaker/*"]
  }
}

resource "aws_iam_role" "sagemaker" {
  name               = "risklens-sagemaker-exec"
  assume_role_policy = data.aws_iam_policy_document.trust["sagemaker"].json
}

resource "aws_iam_role_policy" "sagemaker" {
  name   = "risklens-sagemaker-exec"
  role   = aws_iam_role.sagemaker.id
  policy = data.aws_iam_policy_document.sagemaker.json
}

# ---------------- Scheduler ----------------
data "aws_iam_policy_document" "scheduler" {
  statement {
    actions   = ["lambda:InvokeFunction"]
    resources = [local.fetcher_arn]
  }
}

resource "aws_iam_role" "scheduler" {
  name               = "risklens-scheduler"
  assume_role_policy = data.aws_iam_policy_document.trust["scheduler"].json
}

resource "aws_iam_role_policy" "scheduler" {
  name   = "risklens-scheduler"
  role   = aws_iam_role.scheduler.id
  policy = data.aws_iam_policy_document.scheduler.json
}
