data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

resource "random_password" "loadtest" {
  length  = 32
  special = false
}

resource "aws_ssm_parameter" "loadtest_key" {
  name  = "/risklens/loadtest/key"
  type  = "SecureString"
  value = random_password.loadtest.result
}

resource "aws_cloudwatch_log_group" "backend" {
  name              = "/risklens/backend"
  retention_in_days = 7
}

locals {
  env_file = join("\n", [for k, v in merge(var.app_env, {
    AWS_REGION         = var.region
    AWS_DEFAULT_REGION = var.region
    LOADTEST_KEY_PARAM = aws_ssm_parameter.loadtest_key.name
  }) : "${k}=${v}"])
}

resource "aws_launch_template" "app" {
  name_prefix            = "risklens-app-"
  image_id               = data.aws_ssm_parameter.al2023.value
  instance_type          = var.instance_type
  vpc_security_group_ids = [var.sg_app_id]
  update_default_version = true

  iam_instance_profile { name = var.instance_profile_name }

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  block_device_mappings {
    device_name = "/dev/xvda"
    ebs {
      volume_type           = "gp3"
      volume_size           = 10
      encrypted             = true
      delete_on_termination = true
    }
  }

  user_data = base64encode(templatefile("${path.module}/user_data.sh.tftpl", {
    region      = var.region
    bucket      = var.data_bucket
    release_key = var.release_key
    env_file    = local.env_file
  }))

  tag_specifications {
    resource_type = "instance"
    tags          = { Name = "risklens-app" }
  }

  lifecycle {
    ignore_changes = [image_id] # new AMIs must not trigger instance refreshes on their own
  }
}

resource "aws_lb" "api" {
  name               = "risklens-alb"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [var.sg_alb_id]
  subnets            = var.public_subnet_ids
  idle_timeout       = 60
}

resource "aws_lb_target_group" "api" {
  name                 = "risklens-tg-api"
  port                 = 8000
  protocol             = "HTTP"
  vpc_id               = var.vpc_id
  deregistration_delay = 30

  health_check {
    path                = "/healthz"
    interval            = 15
    healthy_threshold   = 2
    unhealthy_threshold = 2
    timeout             = 5
    matcher             = "200"
  }
}

resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.api.arn
  port              = 80
  protocol          = "HTTP"

  dynamic "default_action" {
    for_each = var.certificate_arn == "" ? [1] : []
    content {
      type             = "forward"
      target_group_arn = aws_lb_target_group.api.arn
    }
  }
  dynamic "default_action" {
    for_each = var.certificate_arn != "" ? [1] : []
    content {
      type = "redirect"
      redirect {
        port        = "443"
        protocol    = "HTTPS"
        status_code = "HTTP_301"
      }
    }
  }
}

resource "aws_lb_listener" "https" {
  count             = var.certificate_arn == "" ? 0 : 1
  load_balancer_arn = aws_lb.api.arn
  port              = 443
  protocol          = "HTTPS"
  ssl_policy        = "ELBSecurityPolicy-TLS13-1-2-2021-06"
  certificate_arn   = var.certificate_arn
  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.api.arn
  }
}

resource "aws_autoscaling_group" "app" {
  name                      = "risklens-asg"
  min_size                  = var.min_size
  desired_capacity          = var.desired_size
  max_size                  = var.max_size
  vpc_zone_identifier       = var.app_subnet_ids
  target_group_arns         = [aws_lb_target_group.api.arn]
  health_check_type         = "ELB"
  health_check_grace_period = 300
  metrics_granularity       = "1Minute"
  enabled_metrics           = ["GroupInServiceInstances", "GroupDesiredCapacity", "GroupTotalInstances"]

  launch_template {
    id      = aws_launch_template.app.id
    version = aws_launch_template.app.latest_version
  }

  instance_refresh {
    strategy = "Rolling"
    preferences { min_healthy_percentage = 50 }
  }

  tag {
    key                 = "Name"
    value               = "risklens-app"
    propagate_at_launch = true
  }

  lifecycle {
    ignore_changes = [desired_capacity, min_size] # the scaling policy and make pause/resume own these values
  }
}

resource "aws_autoscaling_policy" "cpu" {
  name                      = "risklens-cpu-50"
  autoscaling_group_name    = aws_autoscaling_group.app.name
  policy_type               = "TargetTrackingScaling"
  estimated_instance_warmup = 120
  target_tracking_configuration {
    predefined_metric_specification { predefined_metric_type = "ASGAverageCPUUtilization" }
    target_value = 50
  }
}
