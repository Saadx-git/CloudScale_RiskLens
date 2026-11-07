resource "aws_sagemaker_model" "forecast" {
  name               = "risklens-forecast"
  execution_role_arn = var.execution_role_arn

  primary_container {
    image          = var.image_uri
    model_data_url = var.model_data_url
  }
}

resource "aws_sagemaker_endpoint_configuration" "forecast" {
  # name changes with the model data so a retrained model replaces the config cleanly
  name = "risklens-forecast-${substr(md5(var.model_data_url), 0, 8)}"

  production_variants {
    variant_name = "AllTraffic"
    model_name   = aws_sagemaker_model.forecast.name

    serverless_config {
      memory_size_in_mb = 2048
      max_concurrency   = 2
    }
  }

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_sagemaker_endpoint" "forecast" {
  name                 = "risklens-forecast"
  endpoint_config_name = aws_sagemaker_endpoint_configuration.forecast.name
}
