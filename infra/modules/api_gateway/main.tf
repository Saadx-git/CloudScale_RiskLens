resource "aws_apigatewayv2_api" "market" {
  name          = "risklens-market"
  protocol_type = "HTTP"
  cors_configuration {
    allow_origins = ["*"] # public read-only endpoint
    allow_methods = ["GET"]
  }
}

resource "aws_apigatewayv2_integration" "market" {
  api_id                 = aws_apigatewayv2_api.market.id
  integration_type       = "AWS_PROXY"
  integration_uri        = var.lambda_invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_route" "market" {
  api_id    = aws_apigatewayv2_api.market.id
  route_key = "GET /market"
  target    = "integrations/${aws_apigatewayv2_integration.market.id}"
}

resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.market.id
  name        = "$default"
  auto_deploy = true
  default_route_settings {
    throttling_rate_limit  = 10
    throttling_burst_limit = 20
  }
}

resource "aws_lambda_permission" "apigw" {
  statement_id  = "AllowApiGateway"
  action        = "lambda:InvokeFunction"
  function_name = var.lambda_function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.market.execution_arn}/*/*"
}
