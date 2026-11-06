locals {
  common_env = {
    DB_HOST            = var.db_host
    DB_NAME            = "risklens"
    DB_USER            = "risklens"
    DB_PASSWORD_PARAM  = "/risklens/db/password"
    SAGEMAKER_ENDPOINT = var.sagemaker_endpoint
  }

  functions = {
    price-fetcher = {
      vpc = false, memory = 256, timeout = 60, layer = false
      env = { DATA_BUCKET = var.data_bucket }
    }
    prices-ingest = {
      vpc = true, memory = 1024, timeout = 300, layer = false
      env = merge(local.common_env, { JOBS_QUEUE_URL = var.queue_url })
    }
    csv-ingest = {
      vpc = true, memory = 512, timeout = 30, layer = false
      env = local.common_env
    }
    analysis-worker = {
      vpc = true, memory = 2048, timeout = 300, layer = false # numpy/pandas are bundled in the zip
      env = merge(local.common_env, {
        ALERTS_TOPIC_ARN = var.alerts_topic_arn
        REPORTS_BUCKET   = var.reports_bucket
        BEDROCK_MODEL_ID = var.bedrock_model_id
      })
    }
    market-api = {
      vpc = true, memory = 256, timeout = 10, layer = false
      env = local.common_env
    }
  }
}

resource "aws_cloudwatch_log_group" "fn" {
  for_each          = local.functions
  name              = "/aws/lambda/risklens-${each.key}"
  retention_in_days = 7
}

resource "aws_lambda_function" "fn" {
  for_each         = local.functions
  function_name    = "risklens-${each.key}"
  role             = var.role_arns[each.key]
  runtime          = "python3.12"
  architectures    = ["arm64"]
  handler          = "handler.handler"
  filename         = "${var.dist_dir}/${each.key}.zip"
  source_code_hash = filebase64sha256("${var.dist_dir}/${each.key}.zip")
  memory_size      = each.value.memory
  timeout          = each.value.timeout
  layers           = each.value.layer ? [var.pandas_layer_arn] : []

  environment { variables = each.value.env }

  dynamic "vpc_config" {
    for_each = each.value.vpc ? [1] : []
    content {
      subnet_ids         = var.app_subnet_ids
      security_group_ids = [var.sg_lambda_id]
    }
  }

  depends_on = [aws_cloudwatch_log_group.fn]
}

# ---- S3 triggers ----
resource "aws_lambda_permission" "s3_data" {
  statement_id  = "AllowDataBucket"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.fn["prices-ingest"].function_name
  principal     = "s3.amazonaws.com"
  source_arn    = var.data_bucket_arn
}

resource "aws_lambda_permission" "s3_uploads" {
  statement_id  = "AllowUploadsBucket"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.fn["csv-ingest"].function_name
  principal     = "s3.amazonaws.com"
  source_arn    = var.uploads_bucket_arn
}

resource "aws_s3_bucket_notification" "data" {
  bucket = var.data_bucket
  lambda_function {
    lambda_function_arn = aws_lambda_function.fn["prices-ingest"].arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "prices/"
    filter_suffix       = ".csv"
  }
  depends_on = [aws_lambda_permission.s3_data]
}

resource "aws_s3_bucket_notification" "uploads" {
  bucket = var.uploads_bucket
  lambda_function {
    lambda_function_arn = aws_lambda_function.fn["csv-ingest"].arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = "uploads/"
  }
  depends_on = [aws_lambda_permission.s3_uploads]
}

# ---- SQS -> analysis-worker ----
resource "aws_lambda_event_source_mapping" "jobs" {
  event_source_arn        = var.queue_arn
  function_name           = aws_lambda_function.fn["analysis-worker"].arn
  batch_size              = 1
  function_response_types = ["ReportBatchItemFailures"]
  scaling_config { maximum_concurrency = var.worker_max_concurrency }
}
