locals {
  # AWS managed policies
  cache_optimized  = "658327ea-f89d-4fab-a63d-7e88639e58f6"
  cache_disabled   = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad"
  all_but_host_hdr = "b689b0a8-53d0-40ab-baf2-68738e2966ac" # AllViewerExceptHostHeader
}

resource "aws_cloudfront_origin_access_control" "s3" {
  name                              = "risklens-s3-oac"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

# SPA routing without a distribution-wide error rewrite (that would also rewrite API 403/404 responses)
resource "aws_cloudfront_function" "spa" {
  name    = "risklens-spa-rewrite"
  runtime = "cloudfront-js-2.0"
  publish = true
  code    = <<-EOT
    function handler(event) {
      var r = event.request;
      if (r.uri.indexOf('.') === -1) { r.uri = '/index.html'; }
      return r;
    }
  EOT
}

# Signing key for report downloads (private key lives in SSM; the state bucket is private and encrypted)
resource "tls_private_key" "signer" {
  algorithm = "RSA"
  rsa_bits  = 2048
}

resource "aws_cloudfront_public_key" "signer" {
  name        = "risklens-report-signer"
  encoded_key = tls_private_key.signer.public_key_pem
}

resource "aws_cloudfront_key_group" "signer" {
  name  = "risklens-report-signers"
  items = [aws_cloudfront_public_key.signer.id]
}

resource "aws_ssm_parameter" "signer_private" {
  name  = "/risklens/cf/private_key"
  type  = "SecureString"
  value = tls_private_key.signer.private_key_pem
}

resource "aws_ssm_parameter" "signer_id" {
  name  = "/risklens/cf/key_pair_id"
  type  = "String"
  value = aws_cloudfront_public_key.signer.id
}

resource "aws_ssm_parameter" "domain" {
  name  = "/risklens/cf/domain"
  type  = "String"
  value = aws_cloudfront_distribution.main.domain_name
}

resource "aws_cloudfront_distribution" "main" {
  enabled             = true
  default_root_object = "index.html"
  price_class         = "PriceClass_100"
  http_version        = "http2and3"
  aliases             = var.aliases
  comment             = "risklens"

  origin {
    origin_id                = "frontend"
    domain_name              = var.frontend_bucket_domain
    origin_access_control_id = aws_cloudfront_origin_access_control.s3.id
  }
  origin {
    origin_id                = "reports"
    domain_name              = var.reports_bucket_domain
    origin_access_control_id = aws_cloudfront_origin_access_control.s3.id
  }
  origin {
    origin_id   = "api"
    domain_name = var.api_origin_domain != "" ? var.api_origin_domain : var.alb_dns_name
    custom_origin_config {
      http_port              = 80
      https_port             = 443
      origin_protocol_policy = var.api_origin_domain != "" ? "https-only" : "http-only" # shortcut: CloudFront -> ALB is plain HTTP until the ALB has a certificate
      origin_ssl_protocols   = ["TLSv1.2"]
    }
  }

  default_cache_behavior {
    target_origin_id       = "frontend"
    viewer_protocol_policy = "redirect-to-https"
    allowed_methods        = ["GET", "HEAD"]
    cached_methods         = ["GET", "HEAD"]
    compress               = true
    cache_policy_id        = local.cache_optimized
    function_association {
      event_type   = "viewer-request"
      function_arn = aws_cloudfront_function.spa.arn
    }
  }

  ordered_cache_behavior {
    path_pattern           = "/config.json"
    target_origin_id       = "frontend"
    viewer_protocol_policy = "redirect-to-https"
    allowed_methods        = ["GET", "HEAD"]
    cached_methods         = ["GET", "HEAD"]
    cache_policy_id        = local.cache_disabled
  }

  ordered_cache_behavior {
    path_pattern             = "/api/*"
    target_origin_id         = "api"
    viewer_protocol_policy   = "https-only"
    allowed_methods          = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods           = ["GET", "HEAD"]
    cache_policy_id          = local.cache_disabled
    origin_request_policy_id = local.all_but_host_hdr
  }

  ordered_cache_behavior {
    path_pattern           = "/reports/*"
    target_origin_id       = "reports"
    viewer_protocol_policy = "https-only"
    allowed_methods        = ["GET", "HEAD"]
    cached_methods         = ["GET", "HEAD"]
    cache_policy_id        = local.cache_disabled
    trusted_key_groups     = [aws_cloudfront_key_group.signer.id]
  }

  restrictions {
    geo_restriction { restriction_type = "none" }
  }

  viewer_certificate {
    cloudfront_default_certificate = var.certificate_arn == ""
    acm_certificate_arn            = var.certificate_arn == "" ? null : var.certificate_arn
    ssl_support_method             = var.certificate_arn == "" ? null : "sni-only"
    minimum_protocol_version       = var.certificate_arn == "" ? null : "TLSv1.2_2021"
  }
}

# Bucket policies for the two CloudFront-fronted buckets: TLS only + read via this distribution only
data "aws_iam_policy_document" "bucket" {
  for_each = { frontend = [var.frontend_bucket_arn, "/*"], reports = [var.reports_bucket_arn, "/reports/*"] }
  statement {
    sid       = "DenyInsecureTransport"
    effect    = "Deny"
    actions   = ["s3:*"] # Deny-only statement; the standard TLS-enforcement pattern
    resources = [each.value[0], "${each.value[0]}/*"]
    principals {
      type        = "*"
      identifiers = ["*"]
    }
    condition {
      test     = "Bool"
      variable = "aws:SecureTransport"
      values   = ["false"]
    }
  }
  statement {
    sid       = "AllowCloudFrontRead"
    actions   = ["s3:GetObject"]
    resources = ["${each.value[0]}${each.value[1]}"]
    principals {
      type        = "Service"
      identifiers = ["cloudfront.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "AWS:SourceArn"
      values   = [aws_cloudfront_distribution.main.arn]
    }
  }
}

resource "aws_s3_bucket_policy" "frontend" {
  bucket = var.frontend_bucket
  policy = data.aws_iam_policy_document.bucket["frontend"].json
}

resource "aws_s3_bucket_policy" "reports" {
  bucket = var.reports_bucket
  policy = data.aws_iam_policy_document.bucket["reports"].json
}
